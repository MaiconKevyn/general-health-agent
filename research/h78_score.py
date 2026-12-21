"""Score frozen responses locally without sharing any evaluation with generation."""

from concurrent.futures import ThreadPoolExecutor
import time
import json
from threading import Lock
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import h1, h1_score, h2_score, h78, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes


def measure(out, item, case_args, raw, db=None, judge=None):
    name, i, arm = item
    path = h1.prediction(out, *item)
    pred = read(path)
    h78.verify(pred, i, arm, raw)
    key = digest(path)
    dest = path.parent / "scores" / path.name
    if not dest.exists():
        case, ref, catalog = case_args
        result = h1_score.assess(case, ref, pred, catalog, db, judge)
        freeze(dest, dict(response=key, outcome=result))
    rec = read(dest)
    if rec["response"] != key:
        raise ValueError("Changed response")
    result = rec["outcome"]
    cm = result["cm"]
    return (
        dict(
            dataset=name,
            pair=i + 1,
            arm=arm,
            definitions=pred["definitions"],
            status=result["status"],
            cm="" if cm is None else f"{cm:.12f}",
            **sihrd9_score.bill(pred),
        ),
        key,
        pred["response_id"],
    )


def score(args):
    out = args.out
    jobs = h78.load(out)
    cases = h2_score.inputs(
        args,
        {k: [json.dumps(json.loads(s)["job"]) for s in v] for k, v in jobs.items()},
    )
    freeze(
        out / "scoring.json",
        dict(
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
        ),
    )
    judge = sihrd9_score.evaluator(args.source)
    deadline = time.monotonic() + (1800 if args.follow else 0)
    locks = {(n, i): Lock() for n, i in cases}

    def serial(item, *params):
        name, i, _ = item
        with locks[name, i]:
            return measure(out, item, cases[name, i], jobs[name][i], *params)

    tasks = {}
    with (
        ThreadPoolExecutor(6) as sqlite,
        ThreadPoolExecutor(1) as duck,
        connection(args.db, out) as db,
    ):
        sihrd9_score.resources(db)
        for item in h78.schedule():
            name, i, arm = item
            h2_score.wait_for(h1.prediction(out, *item), deadline)
            pool = duck if name == "sihrd9" else sqlite
            params = (db, judge) if pool is duck else ()
            tasks[item] = pool.submit(serial, item, *params)
        h2_score.wait_for(out / "responses.json", deadline)
        receipts = read(out / "responses.json")
        ids = set()
        rows = []
        for name in h1.DATASETS:
            for i in range(100):
                for arm in h78.agent.ARMS:
                    item = (name, i, arm)
                    row, key, identity = tasks[item].result()
                    path = h1.prediction(out, *item)
                    if (
                        key != receipts[str(path.relative_to(out))]
                        or key != digest(path)
                        or identity in ids
                    ):
                        raise ValueError("Misaligned response")
                    ids.add(identity)
                    rows.append(row)
            print(name, len(rows), "scored", flush=True)
    if len(ids) != len(receipts) or len(ids) != h78.N:
        raise ValueError("Incomplete batch")
    (out / "paired.csv").write_bytes(csv_bytes(rows))
