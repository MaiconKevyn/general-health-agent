"""Evaluate the 600 fresh responses in read-only mode, optionally during collection."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import time

from healthbench.run import read, freeze
from healthbench.prepare import digest
from . import h1, h1_score, h2, sample_local, sample_sets, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes


def inputs(args, jobs):
    h1.history(args)
    batch = read(h1.STUDY / "receipts.json")["config"]["inputs"]
    gold = json.loads(
        (args.source / "eval/gold_v32.json").read_text(),
        object_hook=sihrd9_score.decode,
    )["cases"]
    cases = {}
    for name in h1.DATASETS:
        dest = args.out / name
        (dest / "scores").mkdir(exist_ok=True)
        selected, _ = sample_sets.load(name, args.source)
        duck = name == "sihrd9"
        if duck:
            refs = [gold[c["id"]]["rows"] for c in selected]
            audit = args.base / "audit.log"
        else:
            refs = sample_local.audit(dest, name, selected)
            audit = dest / "audit.json"
        if digest(audit) != batch[name]["audit"]:
            raise ValueError("Audit drift")
        for i, (case, ref, s) in enumerate(
            zip(selected, refs, jobs[name], strict=True)
        ):
            if json.loads(s)["question"] != (
                case["question"] if duck else case.question
            ):
                raise ValueError("Question drift")
            cases[name, i] = (
                case,
                ref,
                args.base / "catalog.sqlite" if duck else case.db,
            )
    return cases


def measure(out, item, case_args, raw, route, db=None, judge=None):
    name, i = item
    path = h2.prediction(out, name, i)
    pred = read(path)
    h2.verify(pred, i, raw, route)
    key = digest(path)
    dest = path.parent / "scores" / path.name
    case, ref, catalog = case_args
    if not dest.exists():
        result = h1_score.assess(case, ref, pred, catalog, db, judge)
        freeze(dest, dict(response=key, outcome=result))
    rec = read(dest)
    if rec["response"] != key:
        raise ValueError("Stale score")
    outcome = rec["outcome"]
    cm = outcome["cm"]
    row = dict(
        dataset=name,
        pair=i + 1,
        route=route,
        h2=outcome["status"],
        h2_cm="" if cm is None else f"{cm:.12f}",
        check=pred.get("time_check", "invalid" if pred.get("invalid") else "off"),
        **sihrd9_score.bill(pred),
    )
    return row, key, pred["response_id"]


def wait_for(path, deadline):
    while not path.exists():
        if time.monotonic() > deadline:
            raise ValueError("Missing response. Finish generation before scoring.")
        time.sleep(1)


def score(args):
    out = args.out
    jobs, routes = h2.load(out)
    cases = inputs(args, jobs)
    freeze(
        out / "scoring.json",
        dict(
            config=digest(out / "config.json"),
            modules={
                p.name: digest(p)
                for p in (
                    Path(__file__),
                    Path(h1_score.__file__),
                    Path(sihrd9_score.__file__),
                )
            },
        ),
    )
    judge = sihrd9_score.evaluator(args.source)
    deadline = time.monotonic() + (1200 if args.follow else 0)
    tasks = {}
    with (
        ThreadPoolExecutor(6) as sqlite,
        ThreadPoolExecutor(1) as duck,
        connection(args.db, out) as db,
    ):
        sihrd9_score.resources(db)
        for name, i in h2.schedule():
            wait_for(h2.prediction(out, name, i), deadline)
            pool = duck if name == "sihrd9" else sqlite
            params = (db, judge) if pool is duck else ()
            tasks[name, i] = pool.submit(
                measure,
                out,
                (name, i),
                cases[name, i],
                jobs[name][i],
                routes[name][i],
                *params,
            )
        wait_for(out / "responses.json", deadline)
        receipts = read(out / "responses.json")
        ids = set()
        rows = []
        for name in h1.DATASETS:
            for i in range(100):
                row, key, identity = tasks[name, i].result()
                path = h2.prediction(out, name, i)
                if (
                    key != receipts[str(path.relative_to(out))]
                    or key != digest(path)
                    or identity in ids
                ):
                    raise ValueError("Misaligned generation")
                ids.add(identity)
                rows.append(row)
            print(name, len(rows), "scored", flush=True)
    if len(ids) != len(receipts) or len(ids) != 600:
        raise ValueError("Incomplete collection")
    (out / "paired.csv").write_bytes(csv_bytes(rows))
