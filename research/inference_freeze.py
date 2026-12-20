"""Validate private F predictions and export aligned numeric outcomes without SQL."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from statistics import median

from healthbench import grounding
from healthbench.inference import DETAILS
from healthbench.prepare import digest
from healthbench.run import read, save
from . import inference as study
from . import inference_tables as tables
from .sihrd9_score import bill
from .tables import csv_bytes


def usage(rows):
    result = []
    for level in (*tables.LEVELS, "total"):
        for a in tables.ARMS:
            subset = [
                r
                for r in rows
                if r["arm"] == a and (level == "total" or r["level"] == level)
            ]
            times = sorted(r["usage"]["elapsed_s"] for r in subset)
            totals = {
                k: sum(r["usage"][k] for r in subset)
                for k in ("input", "cached", "written", "long_write", "output")
            }
            result.append(
                dict(
                    level=level,
                    arm=a,
                    n=len(subset),
                    **totals,
                    usd=f"{sum(Decimal(r['usage']['usd']) for r in subset):.9f}",
                    median_s=f"{median(times):.4f}",
                    p95_s=f"{times[len(times) * 95 // 100 - 1]:.4f}",
                    edited=sum(r["validation"]["status"] == "changed" for r in subset),
                    reused=sum(r.get("reused", False) for r in subset),
                )
            )
    return result


def verify_batch(out, base, prev, source):
    _, jobs = study.load(out)
    cfg = read(out / "config.json")
    if (
        cfg["control"] != digest(base / "config.json")
        or cfg["previous"] != digest(prev / "config.json")
        or cfg["ddl"] != digest(prev / "schema.json")
    ):
        raise ValueError("Control drift")
    cases = study.adapter.inputs(source)
    before = study.check_e1(prev, base, cases)
    for i, b in enumerate(before):
        if jobs["f3"][i] != b:
            raise ValueError("Changed F.3 evidence")
        for a, key in (("f1", "conditional_profiles"), ("f2", "contrasts")):
            j = jobs[a][i]
            new = {k: j["evidence"][k] for k in ("legend", key)}
            if (
                set(j) != {"question", "evidence"}
                or j["question"] != b["question"]
                or b["evidence"] | new != j["evidence"]
                or any(v != jobs[a][0]["evidence"][k] for k, v in new.items())
            ):
                raise ValueError("Changed question or context")
    counts = Counter()
    hashes = {a: sha256() for a in tables.NEW}
    for i, a in study.schedule():
        p = study.prediction(out, i, a)
        hashes[a].update(digest(p).encode())
        counts[read(out / f"scores/{a}-{i}.json")["outcome"]["status"]] += 1
    receipts = read(out / "receipts.json")
    if receipts != {
        "ids": len(tables.NEW) * len(cases),
        "statuses": dict(counts),
        "predictions": {a: h.hexdigest() for a, h in hashes.items()},
    }:
        raise ValueError("Prediction receipt mismatch")
    scoring = read(out / "scores/config.json")
    if scoring != {
        "inputs": digest(out / "config.json"),
        "script": digest(Path(__file__).with_name("inference_score.py")),
        "scorer": digest(Path(__file__).with_name("sihrd9_score.py")),
    }:
        raise ValueError("Scoring changed")
    return dict(
        receipts, contexts=cfg["jobs"], protocol=cfg["protocol"], scoring=scoring
    ), cases


def export(out, base, prev, source):
    receipts, cases = verify_batch(out, base, prev, source)
    control = study.control(base)
    pairs = []
    details = []
    ids = set()
    for i, (case, prior) in enumerate(zip(cases, tables.history(), strict=True)):
        pair = dict(
            pair=i + 1, level=case["difficulty"], common98=int(tables.common(prior))
        )
        executed = []
        reused = []
        for a in tables.ARMS:
            if a == "d1":
                path = base / f"predictions/{i}.json"
                row = control[i]
                outcome = row["d1"]
            else:
                folder = prev if a == "e1" else out
                path = study.prediction(folder, i, a)
                row = read(folder / f"scores/{a}-{i}.json")
                outcome = row["outcome"]
            pred = read(path)
            if a != "d1":
                study.verify_record(pred, i, a)
                if (row["ordinal"], row["arm"]) != (i, a):
                    raise ValueError("Invalid index")
            if (
                pred["response_id"] in ids
                or pred["tier"] != "default"
                or row["prediction"] != digest(path)
                or row["usage"] != bill(pred)
            ):
                raise ValueError("Response identity or billing mismatch")
            ids.add(pred["response_id"])
            result = grounding.apply(base / "catalog.sqlite", pred)
            if any(
                result["grounding"][k] != row["validation"][k]
                for k in ("checks", "status")
            ):
                raise ValueError("Local validation changed")
            if a in tables.NEW:
                info = pred.get("details", {})
                if not pred.get("invalid") and set(info) != set(DETAILS[a]):
                    raise ValueError("Changed output schema")
                if a == "f2":
                    pair.update(
                        alternative=int(bool(info.get("alternative"))),
                        clarification=int(bool(info.get("clarification"))),
                    )
                if a == "f3":
                    pair["planned"] = int(
                        bool(info.get("grain") and info.get("visible_columns"))
                    )
                if row["reused"] or result.get("sql"):
                    (reused if row["reused"] else executed).append(
                        (result.get("sql"), outcome)
                    )
            status = outcome["status"]
            pair[a] = status if status in tables.STATUSES else "failed"
            pair[a + "_cm"] = f"{outcome['cm']:.12f}"
            details.append(
                dict(
                    arm=a,
                    level=pair["level"],
                    usage=row["usage"],
                    validation=row["validation"],
                    reused=row.get("reused", False),
                )
            )
        if any(
            item not in executed or item[1]["status"] not in tables.OK | {"mismatch"}
            for item in reused
        ):
            raise ValueError("Reused unmatched score")
        pairs.append(pair)
    metrics, tests = tables.metrics(pairs)
    report = out / "aggregates"
    report.mkdir(exist_ok=True)
    for name, values in [
        ("paired", pairs),
        ("usage", usage(details)),
        ("metrics", metrics),
        ("contrasts", tests),
    ]:
        (report / f"{name}.csv").write_bytes(csv_bytes(values))
    save(report / "receipts.json", receipts)
    tables.verify(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("out", "base", "prev", "source"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    export(study.private(args.out), args.base, args.prev, args.source)
