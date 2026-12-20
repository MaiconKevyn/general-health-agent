"""Audit B.1 against the frozen four-condition study, without invoking a model."""

import argparse
import csv
import itertools
import math
import re
import sqlite3
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from healthbench.datasets import load
from healthbench.evaluation import equal, query
from healthbench.run import read
from . import probes
from .replay import replay
from .tables import ABLATION_STUDY, ROOT, csv_bytes


def projection(case, gold, actual):
    """Oracle: is some projection already correct? Never used to select model outputs."""
    if not gold or not actual:
        return ""
    m, n = len(gold[0]), len(actual[0])
    if m > n or (m == n and case.dataset != "bird") or m > 6 or n > 12:
        return ""
    candidate = [
        [j for j in range(n) if {r[i] for r in gold} == {r[j] for r in actual}]
        for i in range(m)
    ]
    for indices in itertools.islice(itertools.product(*candidate), 500):
        if len(set(indices)) == m and equal(
            case, gold, [tuple(r[j] for j in indices) for r in actual]
        ):
            return ",".join(str(i + 1) for i in indices)
    return ""


def inspect(case, row, folder):
    k = case.key
    pred = read(folder / "predictions" / (k + ".json"))
    sql = pred["sql"]
    status = row["status"]
    result = dict(linked=pred["linked_columns"])
    if status == "sql_error":
        result["error"] = "timeout" if row["error"] == "interrupted" else "sql"
        if result["error"] == "timeout":
            test = probes.timeout_probe(sql)
            if test != sql:
                result["decorrelate"] = int(
                    equal(case, query(case, case.gold), query(case, test))
                )
        return result
    if status not in ("correct_sql", "wrong_result"):
        return result
    gold = query(case, case.gold)
    actual = query(case, sql)

    def match(data):
        return int(equal(case, gold, data))

    if match(actual) != int(status == "correct_sql"):
        raise ValueError(f"Unexpected scoring drift at {k}")
    result["first"] = match([r[:1] for r in actual])
    if status == "wrong_result":
        result.update(
            ng=len(gold),
            np=len(actual),
            cg=len(gold[0]) if gold else 0,
            cp=len(actual[0]) if actual else 0,
            projection=projection(case, gold, actual),
            empty=int(bool(gold) and (not actual or actual == [(None,)])),
        )
        if (
            len(gold) == 1
            and len(actual) > 1
            and gold[0] in actual
            and re.search(r"\blimit\s+1\b", case.gold, re.I)
        ):
            result["one_of_many"] = 1
        if (
            case.dataset == "bird"
            and gold
            and actual
            and len(gold[0]) == len(actual[0])
            and len(set(gold)) == len(set(actual))
        ):

            def key(t):
                return tuple(
                    (0, x) if isinstance(x, (int, float)) else (1, str(x)) for x in t
                )

            if all(
                x == y
                or (
                    isinstance(x, (float, int))
                    and isinstance(y, (float, int))
                    and math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9)
                )
                for a, b in zip(
                    sorted(set(gold), key=key),
                    sorted(set(actual), key=key),
                    strict=True,
                )
                for x, y in zip(a, b, strict=True)
            ):
                result["precision"] = 1
    folded = probes.nocase(sql)

    def compare(name, test):
        if test != sql:
            try:
                result[name] = match(query(case, test))
            except (sqlite3.Error, ValueError, OverflowError):
                result[name] = -1

    if case.dataset == "ehrsql":
        pos = probes.measure(sql)

        def metric(data):
            return probes.project(data, pos)

        values = query(case, folded) if folded != sql else actual
        result.update(
            measure_only=match([(r[pos],) for r in actual]),
            first_bool=match(probes.project(actual)),
            metric=match(metric(actual)),
            nocase=match(values),
            combined=match(probes.project(values)),
            combined_metric=match(metric(values)),
        )
        title_sql = probes.nocase(sql, "long_title")
        compare("title", title_sql)
        title_rows = query(case, title_sql) if title_sql != sql else actual
        result["title_rank_metric"] = match(metric(title_rows))
        result["combined_rank"] = result["combined_metric"]
        for label, source, base in (
            ("rank", sql, actual),
            ("combined_rank", folded, values),
            ("title_rank_metric", title_sql, title_rows),
        ):
            rewrite = probes.ranked(source)
            if not rewrite:
                continue
            control, variant = rewrite
            if query(case, control) != base:
                raise ValueError(f"Ranking control changed rows at {k}")
            ranked = [r[:-1] for r in query(case, variant)]
            result["reranked"] = 1
            if label == "rank":
                result["rank"] = match(ranked)
                result["rank_metric"] = match(metric(ranked))
            else:
                result[label] = match(metric(ranked))
        result["dense"] = int("dense_rank" in case.gold.lower())
    elif case.dataset == "spider":
        compare("nocase", folded)
        for name, test in probes.spider_variants(sql).items():
            compare(name, test)
        for name, test in probes.ref_variants(case).items():
            if test != case.gold:
                result[name] = int(equal(case, query(case, test), actual))
    elif case.db.stem == "superhero":
        compare("sentinels", probes.sentinels(sql))
    elif case.db.stem == "toxicology":
        compare("element", probes.nocase(sql, "element"))
    return result


def run(runs, out):
    if out.exists():
        raise FileExistsError(out)
    replay(ABLATION_STUDY, runs, None, 4)
    folder = runs / "baseline-b1"
    out.mkdir(parents=True, mode=0o700)
    with (folder / "cases.csv").open(newline="") as f:
        rows = {r["key"]: r for r in csv.DictReader(f)}
    for name in ("spider", "ehrsql", "bird"):
        cases = load(name)

        def one(case):
            r = rows[case.key]
            return dict(key=case.key, status=r["status"], **inspect(case, r, folder))

        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(one, cases))
        fields = dict.fromkeys(sorted(set().union(*(r.keys() for r in results))), "")
        (out / (name + ".csv")).write_bytes(
            csv_bytes([{**fields, **r} for r in results])
        )
        print(name, len(results), flush=True)
        for key in sorted(
            fields.keys()
            - {"key", "linked", "status", "error", "ng", "np", "cg", "cp", "projection"}
        ):
            print(
                key,
                Counter(
                    (r["status"] == "correct_sql", r[key]) for r in results if key in r
                ),
                flush=True,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.runs, args.out)
