"""Offline sensitivity tests on frozen C.3. No model calls or writes to the runs."""

import argparse
import csv
import sqlite3
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from healthbench.datasets import load
from healthbench.evaluation import equal, query
from healthbench.run import read
from . import probes
from .diagnose_b1 import inspect, projection
from .replay import replay
from .tables import COMBINED_STUDY, ROOT, csv_bytes


def clinical(case, sql, status):
    gold, original = query(case, case.gold), query(case, sql)

    def match(values):
        return int(equal(case, gold, values))

    if match(original) != (status == "correct_sql"):
        raise ValueError(f"Changed decision at {case.key}")
    pos = probes.measure(sql)
    results = dict(
        dense=int("dense_rank" in case.gold.lower()),
        ng=len(gold),
        np=len(original),
        cg=len(gold[0]) if gold else 0,
        cp=len(original[0]) if original else 0,
        empty=int(bool(gold) and (not original or original == [(None,)])),
        first=match([r[:1] for r in original]),
        projection=projection(case, gold, original) if status == "wrong_result" else "",
        measure=match([(r[pos],) for r in original]),
        metric=match(probes.project(original, pos)),
        dedup=match(list(dict.fromkeys(original))),
    )
    cache = {sql: original}
    for key, modified in (
        ("title", probes.nocase(sql, "long_title")),
        ("nocase", probes.nocase(sql)),
    ):
        if modified not in cache:
            cache[modified] = query(case, modified)
        values = cache[modified]
        if modified != sql:
            results[key] = match(values)
        if key == "nocase":
            results["fold_metric"] = match(probes.project(values, pos))
            results["fold_metric_unique"] = match(
                list(dict.fromkeys(probes.project(values, pos)))
            )
    return results


def diagnose(case, row, folder):
    status = row["status"]
    pred = read(folder / "predictions" / (case.key + ".json"))
    sql = pred["sql"]
    if status == "sql_error":
        return {"error": "timeout" if row["error"] == "interrupted" else "sql"}
    if status not in ("correct_sql", "wrong_result"):
        return {}
    if case.dataset == "ehrsql":
        return clinical(case, sql, status)
    result = inspect(case, row, folder)
    if case.dataset == "bird":
        variant = probes.nocase(sql)
        if variant != sql:
            try:
                result["nocase"] = int(
                    equal(case, query(case, case.gold), query(case, variant))
                )
            except (sqlite3.Error, ValueError, OverflowError):
                result["nocase"] = -1
    return result


def run(runs, out):
    if out.exists():
        raise FileExistsError(out)
    replay(COMBINED_STUDY, runs, None, 4)
    folder = runs / "baseline-c3"
    out.mkdir(parents=True, mode=0o700)
    with (folder / "cases.csv").open(newline="") as f:
        rows = {r["key"]: r for r in csv.DictReader(f)}

    def one(case):
        row = rows[case.key]
        return dict(key=case.key, status=row["status"], **diagnose(case, row, folder))

    for dataset in ("ehrsql", "spider", "bird"):
        with ThreadPoolExecutor(4) as pool:
            data = list(pool.map(one, load(dataset)))
        fields = dict.fromkeys(sorted(set().union(*(r.keys() for r in data))), "")
        (out / f"{dataset}.csv").write_bytes(csv_bytes([{**fields, **r} for r in data]))
        print(dataset, Counter(r["status"] for r in data), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.runs, args.out)
