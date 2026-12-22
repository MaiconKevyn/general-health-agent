"""Post hoc sensitivity to blank text in null tests. Never used by generation."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlglot import exp
from healthbench import grounding, h11, h12
from healthbench.prepare import digest
from healthbench.run import read, freeze
from . import h1_score, h2_score, h10, h14_tables, h18_tables as series, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes
from .variability_generate import private


def variants(sql, dialect):
    try:
        tree = h11.query(sql, dialect)
    except h12.PARSE_ERRORS:
        return {}
    if tree is None:
        return {}
    spans = set()
    for node in tree.find_all(exp.Is):
        col = node.this
        if not (
            isinstance(node.expression, exp.Null)
            and isinstance(col, exp.Column)
            and not col.db
        ):
            continue
        first = col.args.get("table", col.this).meta.get("start")
        last = col.this.meta.get("end")
        if first is not None and last is not None:
            spans.add((first, last))
    if not spans:
        return {}
    literal = length = sql
    for start, end in sorted(spans, reverse=True):
        ref = sql[start : end + 1]
        text = f"TRIM(CAST({ref} AS TEXT))"
        literal = literal[:start] + f"NULLIF({text}, '')" + literal[end + 1 :]
        length = (
            length[:start]
            + f"CASE WHEN LENGTH({text}) > 0 THEN {ref} END"
            + length[end + 1 :]
        )
    return dict(literal=literal, length=length)


def run(args):
    series.verify()
    out = private(args.out)
    out.mkdir(exist_ok=True)
    receipt = read(h14_tables.STUDY / "receipts.json")
    if (
        digest(args.h14 / "h14.json") != receipt["manifests"]["h14"]
        or digest(args.db) != receipt["config"]["database"]
    ):
        raise ValueError("Changed source")
    h10.validate(args.h14, "h14")
    jobs = {}
    for n in series.old.EXPECTED:
        (out / n).mkdir(exist_ok=True)
        if n != "sihrd9":
            for k in ("audit.json", "dataset.json"):
                freeze(out / n / k, read(args.h14 / n / k))
        path = args.h14 / n / "jobs.json"
        if digest(path) != receipt["config"]["inputs"][n]:
            raise ValueError("Unpaired context")
        jobs[n] = read(path)
    cases = h2_score.inputs(args, jobs)
    judge = sihrd9_score.evaluator(args.source)
    data = series.combine(series.rows(series.STUDY / "paired.csv"))

    def check(row, db=None):
        n, i = row["dataset"], int(row["pair"]) - 1
        case, ref, catalog = cases[n, i]
        pred = read(h10.path(args.h14, n, i, "h14"))
        options = variants(
            grounding.apply(catalog, pred)["sql"],
            "DuckDB" if db is not None else "SQLite",
        )
        if not options:
            return None
        record = dict(dataset=n, pair=i + 1, baseline=row["h14"])
        for method, sql in options.items():
            edited = dict(sql=sql, elapsed_s=0, usage={}, model=None, tier=None)
            record[method] = h1_score.assess(case, ref, edited, catalog, db, judge)[
                "status"
            ]
        return record

    with connection(args.db, out) as db, ThreadPoolExecutor(4) as pool:
        tasks = [pool.submit(check, r) for r in data if r["dataset"] != "sihrd9"]
        results = [check(r, db) for r in data if r["dataset"] == "sihrd9"]
        results.extend(f.result() for f in tasks)
    (out / "blank_trials.csv").write_bytes(csv_bytes([r for r in results if r]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ("base", "prior", "source", "db", "h14", "out"):
        parser.add_argument("--" + k, required=True, type=Path)
    run(parser.parse_args())
