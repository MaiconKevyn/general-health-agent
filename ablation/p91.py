"""Publish the finished P9.1 run as results/outcomes/full.csv. No provider calls.

Adds the controls that need no generation: the vote, the draft without induction
(CPT.NI) and the final query without the spelling step (CPT.NOGROUND). Queries that
were not scored yet are scored here, so use the SQLite version of the original run.
"""

import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import sqlite3
import subprocess
from time import monotonic

from evaluation import datasets
from evaluation.scorers import Scorer
from healthbench.adapters.sqlite import SQLite
from healthbench.components import prompt, spelling
from . import report
from .journal import response
from .replay import Journal

TAG = "paper2-pre-reorganizacao"
SQLITE = "3.50.4"
FAMILIES = dict(
    ehrsql=("mimic_iv", "experiments/2026-12-19-d1/trace.csv"),
    eicu=("eicu", "experiments/2026-12-19-transfer/outcomes.csv"),
    mimic_iii=("mimic_iii", "experiments/2026-12-19-transfer/outcomes.csv"),
)
REFUSED = {"abstained", "missed", "correct_abstention"}


def families(name):
    """Published question families by zero-based position."""
    if name not in FAMILIES:
        return {}
    label, path = FAMILIES[name]
    text = subprocess.check_output(
        ["git", "show", f"{TAG}:{path}"], cwd=report.ROOT, text=True
    )
    return {
        int(r["ordinal"]) - 1: r["family"]
        for r in csv.DictReader(StringIO(text))
        if r["dataset"] in (name, label) and r["family"] not in ("", "0")
    }


def drafts(log, name, i, lookup):
    """Final queries of the two local controls."""
    call = log.payload("call", f"{name}/{i}/h14_noind_draft/0")
    raw = prompt.decode(response(call), monotonic())
    yield "cpt_ni", spelling.apply(lookup, raw)
    arm = "h10" if name in report.EHR else "h10_nodoc"
    yield "cpt_noground", log.payload("prediction", f"{name}/{i}/{arm}")["raw"]


def outcome(name, i, config, score, family):
    return dict(
        dataset=name,
        question=i + 1,
        config=config,
        answerable=int(score["answerable"]),
        status=score["status"],
        correct=int(score["correct"]),
        refused=int(score["status"] in REFUSED),
        family=family,
    )


def export(log, name, items, scorer, database=None, winners=None, limit=None):
    groups, lookups = families(name), {}
    counts = Counter()
    for i, case in enumerate(items[:limit]):
        scores, known = {}, {}
        for key, payload in log.db.execute(
            "SELECT key,payload FROM events WHERE kind='score' AND key>=? AND key<?",
            (f"{name}/{i}/", f"{name}/{i}0"),
        ):
            arm = key.split("/")[2]
            scores[arm] = json.loads(payload)
            final = log.payload("prediction", key)["final"]
            known[final["sql"], bool(final["invalid"])] = scores[arm]
        if not scores:
            raise SystemExit(f"{name}/{i} has no score")
        if winners:
            scores["vote"] = scores[winners[i]["winner"]]
        db = database or lookups.setdefault(case.db, SQLite(case.db))
        for config, final in drafts(log, name, i, db.lookup):
            query = final.get("sql"), bool(final.get("invalid"))
            if query not in known:
                counts["scored"] += 1
                known[query] = scorer(case, *query)
            scores[config] = known[query]
        for config, score in scores.items():
            yield outcome(name, i, config, score, groups.get(i, ""))
    print(name, len(items[:limit]), "questions,", counts["scored"], "queries scored")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--votes", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--datasets", nargs="+", choices=datasets.NAMES)
    parser.add_argument("--part", type=Path, required=True, help="Private folder")
    args = parser.parse_args()
    if sqlite3.sqlite_version != SQLITE:
        raise SystemExit(f"Use SQLite {SQLITE}, found {sqlite3.sqlite_version}")
    if not (args.journal / "summary.json").exists():
        raise SystemExit("P9.1 is not finished")
    log = Journal(args.journal)
    args.part.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in args.datasets or datasets.NAMES:
        database = None
        if name == "sihrd9":
            from evaluation import sihrd9

            database = sihrd9.database(args.db, args.part / "sihrd9")
        votes = args.votes / f"{name}.json"
        winners = json.loads(votes.read_text())["rows"] if votes.exists() else None
        scorer = Scorer(database, args.source if database else None)
        items = datasets.load(name, args.source, args.db)
        rows = list(export(log, name, items, scorer, database, winners))
        (args.part / f"{name}.csv").write_text(report.dump(rows))
    parts = [args.part / f"{name}.csv" for name in datasets.NAMES]
    if all(p.exists() for p in parts):
        rows = [r for p in parts for r in report.read(p)]
        (report.RESULTS / "outcomes/full.csv").write_text(report.dump(rows))
        print(len(rows), "outcomes. Add the run to results/runs.csv")


if __name__ == "__main__":
    main()
