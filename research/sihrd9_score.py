"""Local execution and paired evaluation of the SIHRD9 transfer. No model calls."""

import csv
import hashlib
import json
import math
import statistics
import threading
import time
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

from healthbench import grounding
from healthbench.cm import component_match
from healthbench.prepare import digest
from healthbench.run import freeze, read, save
from .sihrd9 import LEVELS, MODEL, TABLES, connect, inputs, verify, private
from .tables import csv_bytes
from .variability_tables import cost


def validate(db, sql, allowed=TABLES, *, series=False):
    import duckdb

    if len(sql.encode()) > 100000:
        raise ValueError("SQL length")
    statements = db.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Expected one SELECT")
    ast = json.loads(db.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
    if ast["error"]:
        raise ValueError("Unrecognized statement")
    stack = [ast]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        if not isinstance(node, dict):
            continue
        if node.get("type") == "TABLE_FUNCTION":
            function = node.get("function", {})
            if (
                not series
                or function.get("class") != "FUNCTION"
                or function.get("catalog")
                or function.get("schema")
                or function.get("function_name", "").lower()
                not in {"range", "generate_series"}
            ):
                raise ValueError("Table function")
        if node.get("type") == "BASE_TABLE" and (
            node.get("catalog_name")
            or node.get("schema_name", "").lower() not in ("", "main")
        ):
            raise ValueError("Schema")
        stack.extend(node.values())
    if not {name.lower() for name in db.get_table_names(sql)} <= allowed:
        raise ValueError("Unauthorized relation")


def execute(db, sql, timeout=30, *, series=False):
    deadline = time.monotonic() + timeout
    timer = threading.Timer(timeout, db.interrupt)
    timer.start()
    try:
        validate(db, sql, series=series)
        cursor = db.execute(sql)
        rows = []
        size = 0
        while batch := cursor.fetchmany(512):
            size += sum(len(str(r).encode()) for r in batch)
            if size > 32_000_000 or len(rows) + len(batch) > 100000:
                raise OverflowError("Result limit")
            rows.extend(batch)
        if time.monotonic() > deadline:
            raise TimeoutError
        return rows
    finally:
        timer.cancel()
        timer.join()


def evaluate(db, judge, case, target, sql, invalid=False, *, series=False):
    import duckdb

    start = time.monotonic()
    if invalid:
        status = "invalid"
    elif not sql:
        status = "abstained"
    else:
        try:
            rows = execute(db, sql, series=series)
            rec = judge(case, {"action": "sql"}, target, rows)
            status = rec["match_mode"] if rec["result_ok"] else "mismatch"
        except (duckdb.InterruptException, TimeoutError):
            status = "timeout"
        except RuntimeError as exc:
            if str(exc) != "Query interrupted":
                raise
            status = "timeout"
        except (ValueError, OverflowError, InvalidOperation, duckdb.Error) as exc:
            status = type(exc).__name__
    return dict(
        status=status,
        elapsed_s=round(time.monotonic() - start, 6),
        cm=component_match(case["gold_sql"], sql),
    )


def evaluator(source):
    # Verify the exact independent scorer before executing its standalone module.
    from .sihrd9 import STUDY

    code = (source / "eval/scoring.py").read_bytes()
    if (
        f"{hashlib.sha256(code).hexdigest()}  eval/scoring.py"
        not in (STUDY / "inputs.sha256").read_text().splitlines()
    ):
        raise ValueError("Changed scorer")
    namespace = {}
    exec(compile(code, "scoring.py", "exec"), namespace)
    return namespace["score"]


def decode(obj):
    return Decimal(obj["decimal"]) if set(obj) == {"decimal"} else obj


def bill(pred):
    usage = pred["usage"]
    detail = usage["prompt_tokens_details"]
    tokens = dict(
        input=usage["prompt_tokens"],
        output=usage["completion_tokens"],
        cached=detail["cached_tokens"],
        written=detail["cache_write_tokens"],
        long_write=(detail.get("cache_write_tokens_details") or {}).get(
            "ttl_12h_tokens", 0
        ),
    )
    return dict(**tokens, usd=str(cost(tokens)), elapsed_s=pred["elapsed_s"])


def specialist(source, cases):
    with (source / "eval/results/terra_luna_400/turnos.csv").open() as f:
        rows = [r for r in csv.DictReader(f) if r["model"] == MODEL]
    index = {(r["id"], int(r["round"])): r for r in rows}
    if len(rows) != 1200 or set(index) != {
        (c["id"], r) for c in cases for r in (1, 2, 3)
    }:
        raise ValueError("Specialist alignment")
    for c in cases:
        if any(index[c["id"], r]["group"] != c["difficulty"] for r in (1, 2, 3)):
            raise ValueError("Specialist level")
    return index


ACCEPTED = {"exato", "superset", "series"}


def measures(rows):
    metrics = []
    for level in (*LEVELS, "total"):
        group = [r for r in rows if level == "total" or r["level"] == level]
        for variant in ["c3", "d1"]:
            scores = [r[variant] for r in group]
            counts = Counter(s["status"] for s in scores)
            ok = [s["status"] in ACCEPTED for s in scores]
            baseline = [r["c3"]["status"] in ACCEPTED for r in group]
            ref = [r["specialist"][0] for r in group]
            executed = sum(ok) + counts["mismatch"]
            metrics.append(
                dict(
                    level=level,
                    variant=variant,
                    n=len(group),
                    accepted=sum(ok),
                    exact=counts["exato"],
                    superset=counts["superset"],
                    series=counts["series"],
                    executed=executed,
                    abstained=counts["abstained"],
                    failed=len(group) - executed - counts["abstained"],
                    cm_pct=f"{100 * statistics.mean(s['cm'] for s in scores):.6f}",
                    changed=sum(r["changed"] for r in group) if variant == "d1" else 0,
                    gains=sum(a and not b for a, b in zip(ok, baseline, strict=True)),
                    losses=sum(b and not a for a, b in zip(ok, baseline, strict=True)),
                    specialist_r1=sum(ref),
                    specialist_3runs=sum(sum(r["specialist"]) for r in group),
                    only_general=sum(a and not b for a, b in zip(ok, ref, strict=True)),
                    only_specialist=sum(
                        b and not a for a, b in zip(ok, ref, strict=True)
                    ),
                )
            )
    return metrics


def resources(db):
    # Match the specialist's thread count. Bound disk spill on large distincts.
    db.execute("SET threads=8")
    db.execute("SET memory_limit='20GB'")
    db.execute("SET max_temp_directory_size='8GB'")


def score(out, source, db_path, cases):
    judge = evaluator(source)
    reference = json.loads(
        (source / "eval/gold_v32.json").read_text(), object_hook=decode
    )["cases"]
    baseline = specialist(source, cases)
    folder = out / "scores"
    folder.mkdir(exist_ok=True)
    sig = hashlib.sha256()
    rows = []
    ids = set()
    freeze(
        folder / "scorer.json",
        dict(scorer=digest(Path(__file__)), config=digest(out / "config.json")),
    )
    with connect(db_path) as db:
        resources(db)
        for i, c in enumerate(cases):
            path = out / "predictions" / f"{i}.json"
            pred = read(path)
            if (
                pred["ordinal"] != i
                or pred["model"] != MODEL
                or not pred["response_id"]
                or pred["response_id"] in ids
            ):
                raise ValueError("Prediction mismatch")
            ids.add(pred["response_id"])
            key = digest(path)
            sig.update(key.encode())
            dest = folder / f"{i}.json"
            if not dest.exists():
                result = grounding.apply(out / "catalog.sqlite", pred)
                raw = result["raw_sql"]
                final = result.get("sql")
                target = reference[c["id"]]["rows"]
                before = evaluate(db, judge, c, target, raw, pred.get("invalid"))
                after = (
                    before if raw == final else evaluate(db, judge, c, target, final)
                )
                save(
                    dest,
                    dict(
                        prediction=key,
                        level=c["difficulty"],
                        c3=before,
                        d1=after,
                        changed=raw != final,
                        validation=result["grounding"],
                        usage=bill(pred),
                        specialist=[
                            bool(int(baseline[c["id"], r]["result_ok"]))
                            for r in (1, 2, 3)
                        ],
                    ),
                )
            row = read(dest)
            if row["prediction"] != key or row["level"] != c["difficulty"]:
                raise ValueError("Changed input")
            rows.append(row)
            if (i + 1) % 50 == 0:
                print(i + 1, "scored", flush=True)
    if len(rows) != 400 or inputs(source) != cases:
        raise ValueError("Incomplete or changed inventory")
    metrics = measures(rows)
    (out / "metrics.csv").write_bytes(csv_bytes(metrics))
    latency = sorted(r["usage"]["elapsed_s"] for r in rows)
    summary = dict(
        predictions_sha256=sig.hexdigest(),
        distinct_ids=len(ids),
        statuses=Counter(r["d1"]["status"] for r in rows),
        grounding=Counter(r["validation"]["status"] for r in rows),
        median_s=statistics.median(latency),
        p95_s=latency[math.ceil(0.95 * len(rows)) - 1],
        usd=str(sum(Decimal(r["usage"]["usd"]) for r in rows)),
        **{
            k: sum(r["usage"][k] for r in rows)
            for k in ("input", "output", "cached", "written", "long_write")
        },
    )
    save(out / "summary.json", summary)
    print(summary)


def recheck(out, source, db_path):
    """Only trigger execution for queries originally rejected for table functions."""
    cases = inputs(source)
    verify(out, db_path)
    summary = read(out / "summary.json")
    folder = out / "scores"
    rows = [read(folder / f"{i}.json") for i in range(len(cases))]
    sig = hashlib.sha256("".join(r["prediction"] for r in rows).encode()).hexdigest()
    if (
        sig != summary["predictions_sha256"]
        or csv_bytes(measures(rows)) != (out / "metrics.csv").read_bytes()
    ):
        raise ValueError("Changed initial scoring")
    judge = evaluator(source)
    gold = json.loads((source / "eval/gold_v32.json").read_text(), object_hook=decode)[
        "cases"
    ]
    dest = out / "series"
    dest.mkdir(exist_ok=True)
    freeze(
        dest / "config.json",
        dict(
            scorer=digest(Path(__file__)),
            baseline=digest(out / "metrics.csv"),
            predictions=sig,
        ),
    )
    n = 0
    with connect(db_path) as db:
        resources(db)
        for i, (case, row) in enumerate(zip(cases, rows, strict=True)):
            path = out / "predictions" / f"{i}.json"
            if digest(path) != row["prediction"]:
                raise ValueError("Prediction mismatch")
            if "ValueError" not in (row["d1"]["status"], row["c3"]["status"]):
                continue
            pred = grounding.apply(out / "catalog.sqlite", read(path))
            checked = {}
            for arm, sql in (("c3", pred["raw_sql"]), ("d1", pred["sql"])):
                if row[arm]["status"] != "ValueError":
                    continue
                if sql not in checked:
                    try:
                        validate(db, sql)
                    except ValueError as exc:
                        if str(exc) != "Table function":
                            continue
                    else:
                        continue
                    try:
                        validate(db, sql, series=True)
                    except ValueError:
                        # Keep the original rejection for any other table function.
                        continue
                    n += 1
                    checkpoint = dest / f"{i}-{arm}.json"
                    if not checkpoint.exists():
                        result = evaluate(
                            db, judge, case, gold[case["id"]]["rows"], sql, series=True
                        )
                        save(checkpoint, result)
                    checked[sql] = read(checkpoint)
                row[arm] = checked[sql]
    (dest / "metrics.csv").write_bytes(csv_bytes(measures(rows)))
    print("Rechecked", n, Counter(r["d1"]["status"] for r in rows))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Recheck local range/series calls after initial scoring"
    )
    for arg in ("source", "out", "db"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    recheck(private(args.out), args.source, args.db)
