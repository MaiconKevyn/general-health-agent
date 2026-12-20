"""Paired temporal counterexamples on disposable, date-shifted SQLite copies."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from healthbench.database import connect, execute
from healthbench.evaluation import scorers
from healthbench.linking.profiler import quote
from healthbench.prepare import EHR, digest
from healthbench.run import read, save
from .transfer import DATA, scorer
from .semantic import DBS, OUT, PLAN, HIT, DIFF, check, shape

SIZES = dict(zip(DBS, (1163, 1792, 1786), strict=True))
DAYS = (30, 365)


def shifted(db, path, days):
    """Create a fresh backup, never open a benchmark for writes."""
    if path.exists() or days not in DAYS:
        raise ValueError("Use a new scratch path and planned offset")
    counts = Counter()
    with (
        closing(connect(db)) as original,
        closing(sqlite3.connect(path, uri=True)) as copy,
    ):
        original.backup(copy)
        with copy:
            for (name,) in copy.execute(
                "SELECT name FROM sqlite_schema WHERE type='table'"
            ):
                table = quote(name)
                cols = [
                    quote(r[1])
                    for r in copy.execute(f"pragma table_info({table})")
                    if r[2].lower().startswith("timestamp")
                ]
                if not cols:
                    continue
                assignments = []
                for col in cols:
                    total, missing, invalid = (
                        copy.execute(f"""select count(*),count(*)-count({col}),
                        count(*) filter(where {col} is not null and
                        (date({col}) is null or substr({col},1,10)!=date({col}))) from {table}""").fetchone()
                    )
                    if invalid:
                        raise ValueError("Invalid date")
                    counts.update(columns=1, values=total - missing, nulls=missing)
                    assignments.append(
                        f"{col}=date({col},'-{days} days')||substr({col},11)"
                    )
                copy.execute(f"UPDATE {table} SET " + ",".join(assignments))
        if copy.execute("pragma integrity_check").fetchall() != [("ok",)]:
            raise ValueError("Integrity check failed")
        # Check all rows field by field against the unmodified source via a read-only attachment.
        copy.execute("ATTACH DATABASE ? AS src", (db.resolve().as_uri() + "?mode=ro",))
        for (name,) in original.execute(
            "SELECT name FROM sqlite_schema WHERE type='table'"
        ):
            table = quote(name)
            diff = []
            for _, n, typ, *_ in original.execute(f"pragma table_info({table})"):
                col = quote(n)
                if typ.lower().startswith("timestamp"):
                    diff.append(f"""(a.{col} is null)!=(b.{col} is null) or
                       (a.{col} is not null and julianday(a.{col})-julianday(b.{col}) is not {days}) or
                       substr(a.{col},11) is not substr(b.{col},11)""")
                else:
                    diff.append(f"a.{col} is not b.{col}")
            n = original.execute(f"select count(*) from {table}").fetchone()[0]
            equal = copy.execute(
                f"select count(*) from src.{table} a join main.{table} b on a.rowid=b.rowid where not ("
                + " or ".join(diff)
                + ")"
            ).fetchone()[0]
            if n != equal:
                raise ValueError("Unexpected change in " + table)
    return dict(counts)


def key(row):
    return row["dataset"] + "-" + str(row["ordinal"])


def boolean(r):
    return r["kind"] in ("existence", "boolean") and r["gold_shape"] in ("0", "1")


def selected(cases):
    strata = {}

    def add(r, tag):
        strata.setdefault(key(r), []).append(tag)

    def sample(pool, tag, size):
        for r in sorted(
            pool,
            key=lambda item: hashlib.sha256(
                f"20261219:{key(item)}:{tag}".encode()
            ).hexdigest(),
        )[:size]:
            add(r, tag)

    for r in cases:
        if r["transition"] == "loss":
            add(r, "loss")
        if r["replay"] != "stable" or not boolean(r):
            continue
        if r["status"] == HIT:
            add(r, "boolean_hit")
        elif r["gold_shape"] == "1" and r["pred_shape"] == "0":
            add(r, "fn")
        elif r["gold_shape"] == "0" and r["pred_shape"] == "1":
            add(r, "fp")
    for d in DBS:
        sub = [r for r in cases if r["dataset"] == d and r["replay"] == "stable"]
        sample([r for r in sub if r["transition"] == "gain"], "gain", 5)
        for status, tag in ((HIT, "time_hit"), (DIFF, "time_error")):
            sample(
                [
                    r
                    for r in sub
                    if not boolean(r) and r["temporal"] and r["status"] == status
                ],
                tag,
                12,
            )
    return strata


def records(out):
    return [
        read(out / "cases" / f"{db}-{i}.json")
        for db, n in SIZES.items()
        for i in range(1, n + 1)
    ]


def test_pair(row, path, process):
    try:
        a, b = [
            execute(path, row[k], 30 if row["dataset"] == "mimic_iv" else 60)
            for k in ("gold", "sql")
        ]
    except (sqlite3.Error, ValueError, OverflowError):
        return "failure"
    if process(a) == process(b):
        return "same"
    if not row["full"] or sorted(map(str, a)) == sorted(map(str, b)):
        return "format"
    if boolean(row):
        return "flip" if {shape(a), shape(b)} == {"0", "1"} else "different"
    return "different"


def main(out):
    check("preflight.sha256")
    check("probes.sha256")
    if read(out / "protocol.json")["hash"] != digest(PLAN / "preflight.sha256"):
        raise ValueError("Different study")
    rows = records(out)
    strata = selected(rows)
    processes = (scorers()[1].process_answer, scorer()[1])
    for d in DBS:
        src = EHR / "mimic_iv.sqlite" if d == "mimic_iv" else DATA / (d + ".sqlite")
        h = digest(src)
        test = [
            r
            for r in rows
            if r["dataset"] == d
            and set(strata.get(key(r), [])) & {"boolean_hit", "time_hit"}
        ]
        print(d, len(test), flush=True)
        for days in DAYS:
            target = out / f"{d}-{days}.json"
            if target.exists():
                continue
            with TemporaryDirectory(dir=out) as tmp:
                file = Path(tmp) / "shifted.sqlite"
                checks = shifted(src, file, days)
                with ThreadPoolExecutor(6) as pool:
                    results = list(
                        pool.map(
                            test_pair,
                            test,
                            [file] * len(test),
                            [processes[int(d != "mimic_iv")]] * len(test),
                        )
                    )
                if digest(src) != h:
                    raise ValueError("Source drift")
                save(
                    target,
                    dict(
                        checks=checks,
                        results=dict(zip(map(key, test), results, strict=True)),
                    ),
                )
                print(days, checks, Counter(results), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=OUT)
    main(p.parse_args().out)
