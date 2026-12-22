"""Read-only paired scoring. Generation does not import evaluation outcomes."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time


from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import h1, h1_score, h2_score, h10, h16, sihrd9_score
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
    pred = h10.path(out, n, i, "h16")
    r = read(pred)
    first = h16.verify(out, n, i, raw, r)
    dest = pred.parent / "scores" / pred.name
    key = digest(pred)
    if not dest.exists() and case_args is not None:
        case, ref, catalog = case_args
        outcome = h1_score.assess(
            case, ref, dict(first, sql=r["sql"]), catalog, db, judge
        )
        initial = (
            outcome
            if first["sql"] == r["sql"]
            else h1_score.assess(case, ref, first, catalog, db, judge)
        )
        freeze(dest, dict(response=key, outcome=outcome, initial=initial))
    saved = read(dest)
    if saved["response"] != key:
        raise ValueError("Unpaired outcome")

    def cm(x):
        return "" if x["cm"] is None else f"{x['cm']:.12f}"

    plan = first.get("plan") or {}
    profile = json.loads(raw)["cardinality"]
    extra = (
        sihrd9_score.bill(r)
        if r["decision"] != "skipped"
        else dict(
            input=0, output=0, cached=0, written=0, long_write=0, usd="0", elapsed_s=0
        )
    )
    return dict(
        dataset=n,
        pair=i + 1,
        status=saved["outcome"]["status"],
        cm=cm(saved["outcome"]),
        initial=saved["initial"]["status"],
        initial_cm=cm(saved["initial"]),
        route=r["route"],
        decision=r["decision"],
        issue=r["issue"],
        source=r["source"],
        strategy=plan.get(
            "strategy", "invalid" if first.get("invalid") else "abstention"
        ),
        joins=len(plan.get("joins", [])),
        stages=len(plan.get("group_stages", [])),
        expanding=sum(
            j["multiplicity"] in ("one_to_many", "many_to_many")
            for j in plan.get("joins", [])
        ),
        links=len(profile["links"]),
        patterns=len(profile["field_patterns"]),
        primary=len(profile["primary_keys"]),
        **sihrd9_score.bill(first),
        **{"review_" + k: v for k, v in extra.items()},
    )


def score(args):
    out = args.out
    jobs = h16.load(out)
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
        for n, i in h16.schedule():
            h2_score.wait_for(h10.path(out, n, i, "h16"), deadline)
            pool = duck if n == "sihrd9" else sqlite
            params = (db, judge) if pool is duck else ()
            tasks[n, i] = pool.submit(
                measure, out, n, i, jobs[n][i], cases[n, i], *params
            )
        h2_score.wait_for(out / "h16.json", deadline)
        h10.validate(out, "h16")
        h10.validate(out, "h16draft")
        rows = []
        for n in h1.DATASETS:
            rows.extend(tasks[n, i].result() for i in range(100))
            print(n, len(rows), "scored", flush=True)
    (out / "paired.csv").write_bytes(csv_bytes(rows))
