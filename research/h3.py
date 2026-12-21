"""Inspect fresh H.2 drafts and request one Luna review only on flagged joins."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import time

from dotenv import dotenv_values
from openai import OpenAI

from healthbench import database, grounding
from healthbench.linking import coverage
from healthbench.prepare import ROOT, digest
from healthbench.run import read, freeze
from . import h1, h2, h2_tables, h2_score, sample_sets, sihrd9, sihrd9_score
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h3"


def seal(out):
    h2_tables.verify()
    h2.load(out)
    previous = h2_tables.STUDY / "receipts.json"
    if digest(out / "routes.json") != read(previous)["config"]["routes"]:
        raise ValueError("Changed H.2 routes")
    freeze(
        out / "h3-protocol.json",
        dict(
            draft=digest(out / "config.json"),
            protocol=digest(STUDY / "protocol.md"),
            previous=digest(previous),
        ),
    )


def location(out, name, i, stage):
    return out / name / stage / f"{i}.json"


def inspect(out, name, i, raw, route, db, catalog):
    path = h2.prediction(out, name, i)
    pred = read(path)
    h2.verify(pred, i, raw, route)
    target = location(out, name, i, "checks")
    job = json.loads(raw)
    if not target.exists():
        started = time.monotonic()
        sql = grounding.apply(catalog, pred).get("sql")
        if name == "sihrd9":
            import duckdb

            def run(query, timeout):
                return sihrd9_score.execute(db, query, timeout)

            options = dict(public=sihrd9.LOOKUPS, errors=(duckdb.Error, RuntimeError))
        else:

            def run(query, timeout):
                return database.execute(catalog, query, timeout)

            options = dict(errors=(sqlite3.Error,))
        report = coverage.inspect(
            sql, job["ddl"], run, dialect=job["dialect"], **options
        )
        freeze(
            target,
            dict(
                draft=digest(path),
                report=report,
                seconds=round(time.monotonic() - started, 6),
            ),
        )
    record = read(target)
    if record["draft"] != digest(path):
        raise ValueError("Stale check")
    return bool(coverage.feedback(record["report"]))


def review(client, out, name, i, raw, route):
    checks = location(out, name, i, "checks")
    dest = location(out, name, i, "reviews")
    if not dest.exists():
        draft = read(h2.prediction(out, name, i))
        result = coverage.revise(
            client, sihrd9.MODEL, json.loads(raw), draft, read(checks)["report"]
        )
        freeze(dest, dict(checks=digest(checks), result=result))
    rec = read(dest)
    result = rec["result"]
    if (
        rec["checks"] != digest(checks)
        or result["route"] != route
        or result["model"] != sihrd9.MODEL
        or result["tier"] not in ("default", "standard")
        or not result["response_id"]
    ):
        raise ValueError("Invalid revision receipt")
    return result["response_id"]


def collect(args):
    out = args.out
    jobs, routes = h2.load(out)
    h1.history(args)
    freeze(
        out / "review-config.json",
        dict(
            protocol=digest(out / "h3-protocol.json"),
            script=digest(Path(__file__)),
            runner=digest(Path(sihrd9_score.__file__)),
        ),
    )
    catalogs = {}
    for name in h1.DATASETS:
        for folder in ("checks", "reviews"):
            (out / name / folder).mkdir(exist_ok=True)
        cases, _ = sample_sets.load(name, args.source)
        catalogs[name] = [
            args.base / "catalog.sqlite" if name == "sihrd9" else c.db for c in cases
        ]
    deadline = time.monotonic() + (1200 if args.follow else 0)
    tasks = {}
    with (
        sihrd9.connect(args.db) as db,
        ThreadPoolExecutor(1) as duck,
        ThreadPoolExecutor(4) as sqlite,
    ):
        for name, i in h2.schedule():
            h2_score.wait_for(h2.prediction(out, name, i), deadline)
            pool = duck if name == "sihrd9" else sqlite
            tasks[
                pool.submit(
                    inspect,
                    out,
                    name,
                    i,
                    jobs[name][i],
                    routes[name][i],
                    db if pool is duck else None,
                    catalogs[name][i],
                )
            ] = (name, i)
        flagged = set()
        for task in as_completed(tasks):
            if task.result():
                flagged.add(tasks[task])
    h2_score.wait_for(out / "responses.json", deadline)
    receipts = read(out / "responses.json")
    ids = set()
    for name, i in h2.schedule():
        path = h2.prediction(out, name, i)
        if digest(path) != receipts[str(path.relative_to(out))]:
            raise ValueError("Changed first generation")
        ids.add(read(path)["response_id"])
    print("Checks complete. Flagged", len(flagged), flush=True)
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    with (
        OpenAI(api_key=key, timeout=120, max_retries=3) as client,
        ThreadPoolExecutor(16) as pool,
    ):
        futures = [
            pool.submit(review, client, out, name, i, jobs[name][i], routes[name][i])
            for name, i in h2.schedule()
            if (name, i) in flagged
        ]
        for n, task in enumerate(as_completed(futures), 1):
            ids.add(task.result())
            if n % 20 == 0 or n == len(flagged):
                print(n, "of", len(flagged), flush=True)
    if len(ids) != 600 + len(flagged):
        raise ValueError("Repeated generation")
    files = [location(out, name, i, "checks") for name, i in h2.schedule()]
    files.extend(location(out, name, i, "reviews") for name, i in sorted(flagged))
    freeze(
        out / "review-receipts.json",
        {str(path.relative_to(out)): digest(path) for path in files},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "review", "score"))
    for key in ("source", "base", "db", "prior", "h1", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    args.out.mkdir(exist_ok=True, parents=True, mode=0o700)
    if args.out == args.h1.resolve():
        parser.error("Use a new folder")
    with (args.out / ".h3.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            h2.prepare(args)
        seal(args.out)
        if args.action == "review":
            collect(args)
        elif args.action == "score":
            from .h3_score import score

            score(args)


if __name__ == "__main__":
    main()
