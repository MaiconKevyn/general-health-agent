"""Post hoc comparison against NOCASE at the exact same saved comparison sites."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from healthbench.datasets import load
from healthbench.run import read
from healthbench.score import evaluate
from .d1_freeze import audit_pair
from .d1_tables import DESIGN, ROOT, SIZES, STUDY, read_rows
from .tables import csv_bytes


def nocase(sql, checks):
    for end in sorted({c["end"] for c in checks}, reverse=True):
        if sql[end - 1] != "'":
            raise ValueError("Not a quoted literal")
        sql = sql[:end] + " COLLATE NOCASE" + sql[end:]
    return sql


def compare(runs, study):
    rows = [
        r
        for r in read_rows((study / "outcomes.csv").read_bytes())
        if r["variant"] == "d1"
    ]
    trace = read_rows((study / "trace.csv").read_bytes())

    def score(item):
        (i, case), row, audit = item
        if (case.dataset, str(i)) != (row["dataset"], row["ordinal"]) or (
            case.dataset,
            str(i),
        ) != (audit["dataset"], audit["ordinal"]):
            raise ValueError("Case mismatch")
        path = Path("predictions") / (case.key + ".json")
        file = runs / DESIGN["d1"] / path
        detail = audit_pair(runs / DESIGN["c3r"] / path, file)
        if any(
            str(detail[k]) != audit[k]
            for k in ("status", "checks", "replaced", "ambiguous")
        ):
            raise ValueError("Trace mismatch")
        status = row["status"]
        if detail["checks"]:
            pred = read(file)
            sql = nocase(pred["raw_sql"], pred["grounding"]["checks"])
            status = evaluate(case, dict(pred, sql=sql))["status"]
        return dict(
            dataset=case.dataset,
            ordinal=i,
            checked=int(bool(detail["checks"])),
            d1=row["status"],
            nocase=status,
        )

    items = (pair for dataset in SIZES for pair in enumerate(load(dataset), 1))
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(score, zip(items, rows, trace, strict=True)))
    for dataset in SIZES:
        print(
            dataset,
            Counter((r["d1"], r["nocase"]) for r in results if r["dataset"] == dataset),
        )
    return csv_bytes(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--study", type=Path, default=STUDY)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.out.open("xb") as stream:
        stream.write(compare(args.runs, args.study))
