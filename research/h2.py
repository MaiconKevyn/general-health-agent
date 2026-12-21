"""Freeze conditional routes, gather fresh Luna responses and resume per question."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import random

from dotenv import dotenv_values
from openai import OpenAI

from healthbench import conditional
from healthbench.prepare import ROOT, digest
from healthbench.run import read, freeze
from . import h1, h1_tables, sample_local, sample_sets, sihrd9
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h2"
SEED = 202612212


def schedule():
    rng = random.Random(SEED)
    for i in rng.sample(range(100), 100):
        for name in rng.sample(h1.DATASETS, len(h1.DATASETS)):
            yield name, i


def protocol():
    cfg = h1.protocol()
    cfg["sources"]["research/h2.py"] = digest(Path(__file__))
    return dict(
        cfg,
        seed=SEED,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h1.STUDY / "receipts.json"),
    )


def decide(job):
    return conditional.route(
        job["ddl"], job["question"], job["evidence"], job["dialect"]
    )


def prepare(args):
    cfg = protocol()
    historical = read(h1.STUDY / "receipts.json")
    h1_tables.verify()
    if (
        digest(args.h1 / "config.json") != historical["scoring"]["config"]
        or digest(args.h1 / "responses.json") != historical["scoring"]["responses"]
        or historical["config"]["selection"] != cfg["selection"]
        or digest(args.db) != cfg["database"]
    ):
        raise ValueError("Changed historical batch or database")
    ddl, prior = h1.history(args)
    routes = {}
    for name in h1.DATASETS:
        items, indices = sample_sets.load(name, args.source)
        dest = args.out / name
        dest.mkdir(exist_ok=True)
        path = args.h1 / name / "jobs.json"
        if name == "sihrd9":
            audit = args.base / "audit.log"
        else:
            sample_local.audit(dest, name, items)
            audit = dest / "audit.json"
        if historical["config"]["inputs"][name] != dict(
            jobs=digest(path), audit=digest(audit)
        ):
            raise ValueError("Changed inputs")
        raw = read(path)
        routes[name] = []
        for s, c, pos in zip(raw, items, indices, strict=True):
            job = json.loads(s)
            if name == "sihrd9":
                if job != dict(ddl=ddl, dialect="DuckDB", **prior[pos]):
                    raise ValueError("Unpaired documented context")
            elif (
                set(job) != {"question", "evidence", "ddl", "reference_time", "dialect"}
                or job["question"] != c.question
                or job["reference_time"] != c.reference_time
                or job["dialect"] != "SQLite"
                or set(job["evidence"]) != {"profile"}
            ):
                raise ValueError("Unpaired SQLite context")
            routes[name].append(decide(job))
        freeze(dest / "jobs.json", raw)
        print(name, routes[name].count("competing"), "of", len(raw), flush=True)
    freeze(args.out / "routes.json", routes)
    freeze(args.out / "config.json", dict(cfg, routes=digest(args.out / "routes.json")))


def load(out):
    routes = read(out / "routes.json")
    if read(out / "config.json") != dict(
        protocol(), routes=digest(out / "routes.json")
    ):
        raise ValueError("Changed generation protocol")
    inputs = read(h1.STUDY / "receipts.json")["config"]["inputs"]
    jobs = {}
    for name in h1.DATASETS:
        path = out / name / "jobs.json"
        if digest(path) != inputs[name]["jobs"]:
            raise ValueError("Changed prompt inputs")
        jobs[name] = read(path)
        if len(jobs[name]) != 100 or routes[name] != [
            decide(json.loads(s)) for s in jobs[name]
        ]:
            raise ValueError("Changed routing")
    return jobs, routes


def prediction(out, name, i):
    return h1.prediction(out, name, i, "h2")


def verify(pred, i, raw, route):
    h1.verify(pred, i, "h2", raw)
    if pred["route"] != route:
        raise ValueError("Unexpected route")


def generate(out, workers):
    jobs, routes = load(out)
    pending = []
    for name, i in schedule():
        path = prediction(out, name, i)
        if path.exists():
            verify(read(path), i, jobs[name][i], routes[name][i])
        else:
            pending.append((name, i))

    def collect(item):
        name, i = item
        raw = jobs[name][i]
        pred = conditional.predict(client, sihrd9.MODEL, **json.loads(raw))
        pred.update(ordinal=i, arm="h2", job=sha256(raw.encode()).hexdigest())
        freeze(prediction(out, name, i), pred)
        verify(pred, i, raw, routes[name][i])

    if pending:
        key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
            "OPENAI_API_KEY"
        )
        with OpenAI(api_key=key, max_retries=3, timeout=120) as client:
            collect(pending[0])
            print("First response saved", flush=True)
            with ThreadPoolExecutor(workers) as pool:
                tasks = [pool.submit(collect, item) for item in pending[1:]]
                try:
                    for n, f in enumerate(as_completed(tasks), 602 - len(pending)):
                        f.result()
                        if n % 25 == 0:
                            print(n, "of 600", flush=True)
                except BaseException:
                    for task in tasks:
                        task.cancel()
                    raise
    paths = [prediction(out, *item) for item in schedule()]
    if len({read(p)["response_id"] for p in paths}) != 600:
        raise ValueError("Duplicate response")
    freeze(out / "responses.json", {str(p.relative_to(out)): digest(p) for p in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "base", "db", "prior", "h1", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument(
        "--follow", action="store_true", help="Score incoming predictions"
    )
    args = parser.parse_args()
    args.out = private(args.out)
    args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    if args.out == args.h1.resolve():
        parser.error("Choose a separate run folder")
    lockfile = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lockfile).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "generate":
            generate(args.out, args.workers)
        else:
            from .h2_score import score

            score(args)


if __name__ == "__main__":
    main()
