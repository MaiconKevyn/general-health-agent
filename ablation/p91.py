"""Publish the finished P9.1 run as results/outcomes/full.csv. No provider calls.

Adds the controls that need no generation: the vote, the draft without induction
(CPT.NI) and the final query without the spelling step (CPT.NOGROUND). Queries that
were not scored yet are scored here, so use the SQLite version of the original run.
"""

import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from time import monotonic

from evaluation import datasets
from evaluation.scorers import Scorer
from healthbench.adapters.sqlite import SQLite
from healthbench.components import prompt, spelling
from . import frozen, report
from .journal import fingerprint, response
from .replay import Journal
from .families import family_for

SQLITE = "3.50.4"
REFUSED = {"abstained", "missed", "correct_abstention"}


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
    lookups = {}
    counts = Counter()
    expected = set(log.payload("config", "r1")["arms"])
    if name in report.EHR:
        expected -= {"h10_nodoc", "h14_nodoc"}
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
        if scores.keys() != expected:
            raise ValueError(f"Incomplete arms for {name}/{i}")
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
            yield outcome(
                name, i, config, score, family_for(name, i, score["answerable"])
            )
    print(name, len(items[:limit]), "questions,", counts["scored"], "queries scored")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--votes", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--datasets", nargs="+", choices=datasets.NAMES)
    parser.add_argument("--part", type=Path, required=True, help="Private folder")
    args = parser.parse_args()
    if sqlite3.sqlite_version != SQLITE:
        raise SystemExit(f"Use SQLite {SQLITE}, found {sqlite3.sqlite_version}")
    audit = frozen.verify(args.journal, args.inventory)
    log = Journal(args.journal)
    with closing(log.db):
        log.db.execute("BEGIN")
        if log.identity != audit["identity"]:
            raise ValueError("Journal identity changed")
        positions = log.payload("config", "r1")["positions"]
        votes = frozen.load_votes(args.votes, audit, positions)
        publish(args, log, positions, votes, audit)


def publish(args, log, positions, votes, audit):
    args.part.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = report.RESULTS / "outcomes/full.csv"
    if target.exists():
        raise ValueError("P9.1 already published")
    identity = fingerprint([audit, votes, SQLITE])

    def receipt(name, text):
        return fingerprint([identity, name, text])

    for name in args.datasets or datasets.NAMES:
        database = None
        if name == "sihrd9":
            from evaluation import sihrd9

            database = sihrd9.database(args.db, args.part / "sihrd9")
        try:
            scorer = Scorer(database, args.source if database else None)
            items = datasets.load(name, args.source, args.db)
            if len(items) != len(positions[name]):
                raise ValueError("Unexpected population")
            rows = list(export(log, name, items, scorer, database, votes.get(name)))
        finally:
            if database:
                database.close()
        text = report.dump(rows)
        (args.part / f"{name}.csv").write_text(text)
        (args.part / f"{name}.sha256").write_text(receipt(name, text))
    parts = [args.part / f"{name}.csv" for name in datasets.NAMES]
    if all(p.exists() for p in parts):
        for p in parts:
            if p.with_suffix(".sha256").read_text() != receipt(p.stem, p.read_text()):
                raise ValueError(f"Stale or changed part: {p.name}")
        rows = [r for p in parts for r in report.read(p)]
        with target.open("x") as out:
            out.write(report.dump(rows))
        print(len(rows), "outcomes. Add the run to results/runs.csv")


if __name__ == "__main__":
    main()
