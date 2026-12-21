"""Post hoc diagnostic only. Count outer SELECT expressions without using gold SQL."""

import argparse
from collections import Counter
import json
from pathlib import Path

import sqlglot

from healthbench.prepare import digest
from healthbench.run import read
from . import h10, h11, h11_tables as tables
from .variability_generate import private


def compare(draft, revision, dialect):
    try:
        before, after = [
            sqlglot.parse_one(sql, read=dialect.lower()) for sql in (draft, revision)
        ]
    except (sqlglot.errors.SqlglotError, RecursionError, ValueError):
        return "unparsed"
    if len(after.selects) > len(before.selects):
        return "more"
    if len(after.selects) < len(before.selects):
        return "fewer"
    return "same"


def inspect(out):
    tables.verify()
    receipts = read(tables.STUDY / "receipts.json")
    if (
        read(out / "config.json") != receipts["config"]
        or digest(out / "h11.json") != receipts["manifests"]["h11"]
    ):
        raise ValueError("Different run")
    jobs = h11.load(out)
    h10.validate(out, "h11")
    pairs = tables.combine(tables.rows(tables.STUDY / "paired.csv"))
    counts = Counter()
    for row in pairs:
        if row["decision"] != "repaired":
            continue
        name, i = row["dataset"], int(row["pair"]) - 1
        raw = jobs[name][i]
        job = json.loads(raw)
        prediction = read(h10.path(out, name, i, "h11"))
        h11.verify(prediction, i, raw)
        if prediction["decision"] != row["decision"]:
            raise ValueError("Decision drift")
        shape = compare(job["draft"], prediction["sql"], job["dialect"])
        gained, lost = tables.changes([row], "h10", "h11")
        counts[shape, "gain" if gained else "loss" if lost else "stable"] += 1
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    for (shape, status), count in sorted(
        inspect(private(parser.parse_args().out)).items()
    ):
        print(shape, status, count)
