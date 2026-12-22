"""Post hoc replay on H.14 misses. Never used by the agent or primary estimates."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import read, freeze
from . import h1_score, h2_score, h15, h15_tables as tables, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes
from .variability_generate import private


def summarize(rows):
    summary = []
    for name in sorted({r["dataset"] for r in rows}):
        group = [r for r in rows if r["dataset"] == name]
        matched = [
            {kind for kind, status in x["trials"] if status in tables.old.HITS}
            for x in group
        ]
        trials = [status for x in group for _, status in x["trials"]]
        summary.append(
            dict(
                dataset=name,
                misses=len(group),
                with_options=sum(bool(x["trials"]) for x in group),
                trials=len(trials),
                execution_failures=sum(s not in tables.old.EXECUTED for s in trials),
                matching_trials=sum(s in tables.old.HITS for s in trials),
                any_match=sum(bool(kinds) for kinds in matched),
                **{
                    key: sum(key in kinds for kinds in matched)
                    for key in tables.FAMILIES
                },
            )
        )
    return summary


def run(args):
    out = private(args.out)
    tables.verify()
    if digest(out / "paired.csv") != digest(tables.STUDY / "paired.csv"):
        raise ValueError("Expected the completed study")
    jobs = h15.load(out)
    cases = h2_score.inputs(args, jobs)
    judge = sihrd9_score.evaluator(args.source)
    pairs = tables.combine(tables.rows(out / "paired.csv"))
    folder = out / "diagnosis"
    folder.mkdir(exist_ok=True)
    freeze(
        folder / "manifest.json",
        dict(
            script=digest(Path(__file__)), study=digest(tables.STUDY / "receipts.json")
        ),
    )

    def replay(n, i, db=None):
        raw = jobs[n][i]
        path = folder / f"{n}-{i}.json"
        key = sha256(raw.encode()).hexdigest()
        if not path.exists():
            case, ref, catalog = cases[n, i]
            trials = []
            for choice in json.loads(raw)["choices"]:
                pred = dict(
                    sql=choice["sql"], elapsed_s=0, usage={}, model=None, tier=None
                )
                result = h1_score.assess(case, ref, pred, catalog, db, judge)
                trials.append([choice["kind"], result["status"]])
            freeze(path, dict(job=key, dataset=n, trials=trials))
        record = read(path)
        if record["job"] != key or record["dataset"] != n:
            raise ValueError("Unpaired diagnostic")
        return record

    rows = []
    with (
        ThreadPoolExecutor(6) as sqlite,
        ThreadPoolExecutor(1) as duck,
        connection(args.db, folder) as db,
    ):
        sihrd9_score.resources(db)
        tasks = []
        for r in pairs:
            if not int(r["answerable"]) or r["h14"] in tables.old.HITS:
                continue
            n, i = r["dataset"], int(r["pair"]) - 1
            tasks.append(
                duck.submit(replay, n, i, db)
                if n == "sihrd9"
                else sqlite.submit(replay, n, i)
            )
        for f in as_completed(tasks):
            rows.append(f.result())
            if len(rows) % 20 == 0:
                print(len(rows), "of", len(tasks), flush=True)
    data = csv_bytes(summarize(rows))
    (folder / "diagnosis.csv").write_bytes(data)
    print(data.decode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "db", "base", "prior", "h10", "h14", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    run(parser.parse_args())
