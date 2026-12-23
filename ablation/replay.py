"""Prove that the current agent sends the requests recorded by run P9.1.

Offline. It rebuilds every generation request and compares its hash with the private
journal, then repeats the local spelling step. It never reads scores.
"""

import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from evaluation import datasets, sihrd9
from healthbench.adapters.sqlite import SQLite
from healthbench.agent import Agent, Knowledge
from healthbench.config import PRESETS
from .journal import fingerprint, response

MODEL = "gpt-6-luna"
# Current preset: recorded request, and the arm that holds the final query.
# Without any description the catalog is empty, so CPT.NONE repeats D.1.
ARMS = {
    "c3": ("c3", "c3"),
    "d1": ("c3", "d1"),
    "cpt_none": ("c3", "d1"),
    "h7": ("h7", "h7"),
    "h8": ("h8", "h8"),
    "h10": ("h10", "h10"),
    "h10_nodoc": ("h10_nodoc", "h10_nodoc"),
    "cpt_ni": ("h14_noind_draft", None),  # Its final query also passed a review.
}

# The EHR never had a dictionary, so H.10 is already the candidate there.
CANDIDATE = ("h10_nodoc", "h10")
REFUSED = {"abstained", "missed", "correct_abstention"}


class Journal:
    def __init__(self, folder):
        path = (Path(folder) / "journal.sqlite").resolve()
        self.db = sqlite3.connect(
            path.as_uri() + "?mode=ro", uri=True, check_same_thread=False
        )
        self.identity = fingerprint(self.payload("config", "r1"))

    def payload(self, kind, key):
        row = self.db.execute(
            "SELECT payload FROM events WHERE kind=? AND key=?", (kind, key)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def matches(self, stage, request):
        row = self.db.execute(
            "SELECT context FROM events WHERE kind='intent' AND key=?", (stage,)
        ).fetchone()
        return bool(row) and row[0] == fingerprint([self.identity, request])

    def answered(self, scope, request):
        """The candidate's answer to this exact request for the same question."""
        if scope.startswith("catalog/"):
            prefix = scope.rsplit("/", 1)[0]
            stages = [
                key
                for (key,) in self.db.execute(
                    "SELECT key FROM events WHERE kind='intent' AND key>? AND key<?",
                    (f"{prefix}/", f"{prefix}0"),
                )
            ]
        else:
            stages = [f"{scope}/{arm}/0" for arm in CANDIDATE]
        for stage in stages:
            if self.matches(stage, request):
                record = self.payload("call", stage)
                if record:
                    return stage, record

    def scored(self, scope):
        """Scores already given to the candidate's query, by query."""
        for arm in CANDIDATE:
            final = self.payload("prediction", f"{scope}/{arm}")
            score = self.payload("score", f"{scope}/{arm}")
            if final and score:
                final = final["final"]
                refused = score["status"] in REFUSED
                query = final["sql"], bool(final["invalid"])
                return {query: dict(score, refused=refused)}
        return {}


class Recorded:
    """Answer each request from the journal and check that it is the same request."""

    def __init__(self, journal, counts):
        self.journal, self.counts = journal, counts
        self.stage = None
        self.chat = SimpleNamespace(completions=self)

    def create(self, **request):
        name = request["response_format"]["json_schema"]["name"]
        stage, label = self.stage
        if name == "glossary":
            stage, label = f"{self.catalog}/{self.part}/0", "catalog"
            self.part += 1
        self.counts[label, self.journal.matches(stage, request)] += 1
        return response(self.journal.payload("call", stage))

    def connect(self, name, version):
        self.catalog, self.part = f"catalog/{name}/{version}", 0


def replay(journal, name, items, database, dictionary, counts, limit=None):
    client = Recorded(journal, counts)
    version = database.fingerprint()
    client.connect(name, version)
    knowledge = Knowledge(database, client, MODEL, dictionary)
    agents = {}
    for i, case in items[:limit]:
        for preset, (stage, arm) in ARMS.items():
            if name in datasets.HEALTH[:3] and preset == "h10_nodoc":
                continue
            client.stage = (f"{name}/{i}/{stage}/0", preset)
            if preset not in agents:
                agents[preset] = Agent(knowledge, PRESETS[preset])
            agent = agents[preset]
            evidence, _ = agent.evidence(case.question)
            raw = agent.generate(case.question, case.reference_time, evidence)
            if arm is None:
                continue
            final = journal.payload("prediction", f"{name}/{i}/{arm}")["final"]
            counts[f"{preset} sql", agent.finish(raw).get("sql") == final["sql"]] += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("dataset", choices=datasets.NAMES)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--db", type=Path)
    parser.add_argument("--limit", type=int, help="Questions per database")
    args = parser.parse_args()
    counts = Counter()
    items = datasets.load(args.dataset, args.source, args.db)
    documents = datasets.dictionaries(args.dataset, args.source)
    groups = {}
    for i, case in enumerate(items):
        groups.setdefault(case.db, []).append((i, case))
    with TemporaryDirectory() as folder:
        for path, group in groups.items():
            duck = args.dataset == "sihrd9"
            database = sihrd9.database(path, folder) if duck else SQLite(path)
            with closing(database) if duck else closing(SimpleNamespace(close=int)):
                replay(
                    Journal(args.journal),
                    args.dataset,
                    group,
                    database,
                    documents(database),
                    counts,
                    args.limit,
                )
    for label in sorted({k for k, _ in counts}):
        same, different = counts[label, True], counts[label, False]
        print(f"{args.dataset:10} {label:14} iguais {same:5} diferentes {different}")
    if any(n for (_, ok), n in counts.items() if not ok):
        raise SystemExit("O agente atual não reproduz os pedidos registrados")


if __name__ == "__main__":
    main()
