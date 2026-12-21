"""Post-hoc, reference-guided SIHRD9 replay. Never import in an agent or generator."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import sqlglot
from sqlglot import exp

from healthbench.run import read
from . import g1, g1_repair, sihrd9 as sih, sihrd9_score as scoring
from .variability_generate import private


def dates(sql):
    return [
        c.this
        for c in sqlglot.parse_one(sql, read="duckdb").find_all(exp.Column)
        if c.name.upper() in ("DT_INTER", "DT_SAIDA")
    ]


def substitute(sql, reference):
    cols = dates(sql)
    if {c.name.upper() for c in cols} != {"DT_INTER"} or {
        c.name.upper() for c in dates(reference)
    } != {"DT_SAIDA"}:
        return None
    spans = {(c.meta["start"], c.meta["end"] + 1) for c in cols}
    for a, b in sorted(spans, reverse=True):
        if sql[a:b].strip('"').upper() != "DT_INTER":
            raise ValueError("Unexpected column span")
        sql = sql[:a] + sql[a:b].upper().replace("DT_INTER", "DT_SAIDA") + sql[b:]
    return sql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "source", "db"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    out = private(args.out)
    cases = sih.inputs(args.source)
    g1.verify_first(out, cases, g1.settings(out, args.db))
    if read(out / "final_hashes.json") != g1_repair.snapshot(out, cases):
        raise ValueError("Changed G.1 decisions")
    judge = scoring.evaluator(args.source)
    gold = json.loads(
        (args.source / "eval/gold_v32.json").read_text(), object_hook=scoring.decode
    )["cases"]
    counts = Counter()
    with sih.connect(args.db) as db, (out / "outcomes.csv").open() as stream:
        scoring.resources(db)
        for r in csv.DictReader(stream):
            if r["revised"] != "1" or r["g1"] != "mismatch":
                continue
            i = int(r["position"])
            case = cases[i]
            original = read(out / "decisions" / f"{i}.json")["sql"]
            sql = substitute(original, case["gold_sql"])
            if sql:
                result = scoring.evaluate(
                    db, judge, case, gold[case["id"]]["rows"], sql, series=True
                )
                counts[result["status"]] += 1
    print("Reference-guided diagnostic only", counts.total(), dict(counts))


if __name__ == "__main__":
    main()
