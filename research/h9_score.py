"""Read-only paired scoring. Generation does not import evaluation outcomes."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time

from healthbench.linking.probes import KINDS
from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import h1, h1_score, h2_score, h9, sihrd9_score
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
    plan, checks, pred = [h9.path(out, n, i, k) for k in ("plan", "checks", "h9")]
    p, c, r = map(read, (plan, checks, pred))
    for k, response in (("plan", p), ("h9", r)):
        h1.verify(response, i, k, h9.raw_job(out, n, i, k, raw))
    if c["plan"] != digest(plan) or len(p["tests"]) != c["requested"]:
        raise ValueError("Unpaired checks")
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
    kinds = Counter(f["kind"] for f in c["facts"])
    row = dict(
        dataset=n,
        pair=i + 1,
        status=outcome["status"],
        cm="" if cm is None else f"{cm:.12f}",
        invalid_plan=int(p["invalid"]),
        requested=c["requested"],
        rejected=c["rejected"],
        sparse=c["sparse"],
        failed=c["failed"],
        facts=len(c["facts"]),
        **{k: kinds[k] for k in KINDS},
        local_s=c["elapsed_s"],
    )
    for k, response in (("plan", p), ("sql", r)):
        row.update(
            {
                k + "_" + field: value
                for field, value in sihrd9_score.bill(response).items()
            }
        )
    return row


def score(args):
    out = args.out
    jobs = h9.load(out)
    for arm in ("plan", "checks"):
        h9.validate(out, arm)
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
        for n, i in h9.schedule():
            h2_score.wait_for(h9.path(out, n, i, "h9"), deadline)
            pool = duck if n == "sihrd9" else sqlite
            params = (db, judge) if pool is duck else ()
            tasks[n, i] = pool.submit(
                measure, out, n, i, jobs[n][i], cases[n, i], *params
            )
        h2_score.wait_for(out / "h9.json", deadline)
        h9.validate(out, "h9")
        rows = []
        for n in h1.DATASETS:
            rows.extend(tasks[n, i].result() for i in range(100))
            print(n, len(rows), "scored", flush=True)
    (out / "paired.csv").write_bytes(csv_bytes(rows))
