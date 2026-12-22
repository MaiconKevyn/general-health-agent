"""Offline diagnostic only. Check available edits on answerable H.14 misses."""

import argparse
import json
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import freeze
from . import h1_score, h2_score, h19, h19_tables as tables
from .tables import csv_bytes
from .variability_generate import private


def summarize(records):
    groups = []
    for name in tables.old.EXPECTED:
        batch = [r for r in records if r["dataset"] == name]
        trials = [outcome for r in batch for outcome in r["trials"]]
        groups.append(
            dict(
                dataset=name,
                misses=len(batch),
                with_options=sum(bool(x["trials"]) for x in batch),
                trials=len(trials),
                failures=sum(v not in tables.old.EXECUTED for v in trials),
                matches=sum(v in tables.old.HITS for v in trials),
                questions_matched=sum(
                    any(v in tables.old.HITS for v in r["trials"]) for r in batch
                ),
            )
        )
    return groups


def run(args):
    from .discovery_score import connection
    from . import sihrd9_score

    out = private(args.out)
    tables.verify()
    if digest(out / "paired.csv") != digest(tables.STUDY / "paired.csv"):
        raise ValueError("Expected the completed H.19 study")
    jobs = h19.load(out)
    cases = h2_score.inputs(args, jobs)
    pairs = tables.combine(tables.rows(out / "paired.csv"))
    judge = sihrd9_score.evaluator(args.source)
    folder = out / "diagnosis"
    folder.mkdir(exist_ok=True)
    records = []
    with connection(args.db, folder) as db:
        sihrd9_score.resources(db)
        for row in pairs:
            if not int(row["answerable"]) or row["h14"] in tables.old.HITS:
                continue
            n, i = row["dataset"], int(row["pair"]) - 1
            case, ref, catalog = cases[n, i]
            trials = []
            for option in json.loads(jobs[n][i])["choices"]:
                pred = dict(
                    sql=option["sql"], elapsed_s=0, usage={}, model=None, tier=None
                )
                outcome = h1_score.assess(
                    case, ref, pred, catalog, db if n == "sihrd9" else None, judge
                )
                trials.append(outcome["status"])
            records.append(dict(dataset=n, pair=i + 1, trials=trials))
    freeze(folder / "trials.json", records)
    result = csv_bytes(summarize(records))
    (folder / "diagnosis.csv").write_bytes(result)
    print(result.decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "db", "base", "prior", "h10", "h14", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    run(parser.parse_args())
