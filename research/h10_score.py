"""Read-only paired scoring. Generation does not import evaluation outcomes."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time


from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import h1, h1_score, h2_score, h10, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes


def manifest(out):
    return dict(
        config=digest(out / "config.json"),
        modules={
            p.name: digest(p)
            for p in (
                Path(__file__),
                Path(h1_score.__file__),
                Path(h2_score.__file__),
                Path(sihrd9_score.__file__),
            )
        },
    )


def measure(out, n, i, raw, case_args=None, db=None, judge=None):
    pred = h10.path(out, n, i, "h10")
    r = read(pred)
    h1.verify(r, i, "h10", raw)
    dest = pred.parent / "scores" / pred.name
    key = digest(pred)
    if not dest.exists() and case_args is not None:
        case, ref, catalog = case_args
        outcome = h1_score.assess(case, ref, r, catalog, db, judge)
        freeze(dest, dict(response=key, outcome=outcome))
    saved = read(dest)
    if saved["response"] != key:
        raise ValueError("Unpaired outcome")
    outcome = saved["outcome"]
    cm = outcome["cm"]
    entries = json.loads(raw)["entries"]
    counts = {
        k: sum(k in entry for entry in entries.values())
        for k in ("declared", "observed", "documented", "inferred")
    }
    return dict(
        dataset=n,
        pair=i + 1,
        status=outcome["status"],
        cm="" if cm is None else f"{cm:.12f}",
        **counts,
        **sihrd9_score.bill(r),
    )


def score(args):
    out = args.out
    jobs = h10.load(out)
    cases = h2_score.inputs(args, jobs)
    freeze(out / "scoring.json", manifest(out))
    judge = sihrd9_score.evaluator(args.source)
    deadline = time.monotonic() + (1800 if args.follow else 0)
    tasks = {}
    with (
        ThreadPoolExecutor(6) as sqlite,
        ThreadPoolExecutor(1) as duck,
        connection(args.db, out) as db,
    ):
        sihrd9_score.resources(db)
        for n, i in h10.schedule():
            h2_score.wait_for(h10.path(out, n, i, "h10"), deadline)
            pool = duck if n == "sihrd9" else sqlite
            params = (db, judge) if pool is duck else ()
            tasks[n, i] = pool.submit(
                measure, out, n, i, jobs[n][i], cases[n, i], *params
            )
        h2_score.wait_for(out / "h10.json", deadline)
        h10.validate(out, "h10")
        rows = []
        for n in h1.DATASETS:
            rows.extend(tasks[n, i].result() for i in range(100))
            print(n, len(rows), "scored", flush=True)
    (out / "paired.csv").write_bytes(csv_bytes(rows))
