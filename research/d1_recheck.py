"""Replay changed queries without historical scores. Export no literals or answers."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3

from healthbench.database import execute
from healthbench.run import read
from .external_d1 import PLAN, normalized, sources
from .transfer import load, validated, scorer, answer_hash
from .tables import csv_bytes
from .d1_tables import read_rows


def shape(rows):
    if not rows:
        return "empty"
    if all(v is None for row in rows for v in row):
        return "null_only"
    if rows == [(0,)]:
        return "scalar_zero"
    return "other"


def direct(db, sql, ref, process):
    try:
        rows = execute(db, sql, 60)
    except (ValueError, sqlite3.Error, OverflowError):
        return "sql_error", "error"
    if not ref["answerable"]:
        return "unanswerable_attempt", "excluded"
    hit = answer_hash(process(rows)) == ref["result"]
    return ("correct_sql" if hit else "wrong_result"), shape(rows)


def analyze(folder):
    items, _ = load()
    audit = validated(items)
    src = sources(items)
    post, process = scorer()
    first = read_rows((PLAN / "outcomes.csv").read_bytes())
    tasks = []
    for c, ref, old in zip(items, audit, first, strict=True):
        record = read(folder / "validated" / (c.key + ".json"))
        raw = src[c.key][0]
        checks = record["grounding"]["checks"]
        a = normalized(record["raw_sql"], checks, post)
        b = normalized(record.get("sql"), checks, post)
        if (c.dataset, c.id) != (old["dataset"], old["ordinal"]) or (
            record["response_id"] != raw["response_id"]
            or record["raw_sql"] != raw.get("sql")
        ):
            raise ValueError("Wrong pair")
        edits = [q for q in checks if q["decision"] == "replaced"]
        if a[0] != b[0] or len(edits) != int(old["replaced"]):
            raise ValueError("Official SQL or edit drift")
        if not edits:
            continue
        fields = sorted({(q["table"] + "." + q["column"]).lower() for q in edits})
        row = dict(
            dataset=c.dataset,
            ordinal=c.id,
            fields="+".join(fields),
            edits=len(edits),
            answerable=int(ref["answerable"]),
            masked=int(a[1] == b[1]),
        )
        tasks.append((row, c.db, ref, a[0], a[1], b[1]))

    def pair(task):
        row, db, ref, published, before, after = task
        # A fresh connection for each distinct statement within this question.
        results = {
            q: direct(db, q, ref, process)
            for q in dict.fromkeys((published, before, after))
        }
        row["executions"] = len(results)
        for label, sql in (
            ("published", published),
            ("before", before),
            ("after", after),
        ):
            row[label], row[label + "_shape"] = results[sql]
        return row

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(pair, tasks))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = analyze(args.runs)
    with args.out.open("xb") as f:
        f.write(csv_bytes(rows))
    print(
        "Replayed",
        len(rows),
        "edits with",
        sum(r["executions"] for r in rows),
        "queries",
    )
