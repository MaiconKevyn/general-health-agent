"""Freeze D.1 inputs separately from the evaluator. Resume one receipt per arm."""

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

from healthbench import d1_variants as agent
from healthbench.linking.context import ContextBuilder
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import h1, h2, h3_tables, sample_sets, sihrd9, discovery
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h456"
SEED = 20261221456
N = 600 * len(agent.ARMS)


def schedule():
    rng = random.Random(SEED)
    for name, i in h2.schedule():
        for arm in rng.sample(agent.ARMS, len(agent.ARMS)):
            yield name, i, arm


def protocol():
    cfg = h2.protocol()
    cfg["sources"]["research/h456.py"] = digest(Path(__file__))
    return dict(
        cfg,
        seed=SEED,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h3_tables.STUDY / "receipts.json"),
    )


def build(job, arm):
    evidence = job["evidence"]
    if arm == "h4":
        evidence = (evidence or {}) | {"profile": job["profile"]}
    return dict(
        ddl=job["ddl"],
        question=job["question"],
        dialect=job["dialect"],
        reference_time=job["reference_time"],
        evidence=evidence,
        arm=arm,
    )


def prepare(args):
    out = args.out
    h3_tables.verify()
    discovery.control(args.base)
    # Use the historical manifests only to audit and recover profiles.
    (out / "history").mkdir(exist_ok=True)
    h2.prepare(argparse.Namespace(**(vars(args) | {"out": out / "history"})))
    historical, _ = h2.load(out / "history")
    frozen = read(args.base / "jobs.json")
    stamps = {}
    for name in h1.DATASETS:
        folder = out / name
        folder.mkdir(exist_ok=True)
        cases, positions = sample_sets.load(name, args.source)
        jobs = []
        cache = {}
        for c, pos, s in zip(cases, positions, historical[name], strict=True):
            old = json.loads(s)
            if name == "sihrd9":
                evidence = frozen[pos]["evidence"]
                if frozen[pos]["question"] != old["question"]:
                    raise ValueError("Control mismatch")
            else:
                if c.db not in cache:
                    cache[c.db] = ContextBuilder.from_database(c.db)
                evidence = cache[c.db].build(c.question)
            job = dict(
                ddl=old["ddl"],
                question=old["question"],
                dialect=old["dialect"],
                reference_time=old.get("reference_time"),
                evidence=evidence,
                profile=old["evidence"]["profile"],
            )
            jobs.append(json.dumps(job, ensure_ascii=False))
        path = folder / "jobs.json"
        freeze(path, jobs)
        stamps[name] = digest(path)
        print(
            name,
            "linked",
            sum(bool(json.loads(s)["evidence"]) for s in jobs),
            "active",
            sum(decision(s, "h5") == "competing" for s in jobs),
            flush=True,
        )
    freeze(out / "config.json", dict(protocol(), inputs=stamps))


def decision(raw, arm):
    job = json.loads(raw)
    return agent.route(arm, job["ddl"], job["question"], job["dialect"])


def load(out):
    cfg = read(out / "config.json")
    stamps = cfg.pop("inputs")
    if cfg != protocol():
        raise ValueError("Protocol changed")
    jobs = {}
    for name in h1.DATASETS:
        path = out / name / "jobs.json"
        if digest(path) != stamps[name]:
            raise ValueError("Changed inputs")
        jobs[name] = read(path)
        if len(jobs[name]) != 100:
            raise ValueError("Missing input")
    return jobs


def verify(pred, i, arm, raw):
    h1.verify(pred, i, arm, raw)
    if pred["route"] != decision(raw, arm):
        raise ValueError("Changed route")


def generate(out, workers):
    jobs = load(out)
    pending = []
    for name, i, arm in schedule():
        path = h1.prediction(out, name, i, arm)
        if path.exists():
            verify(read(path), i, arm, jobs[name][i])
        else:
            pending.append((name, i, arm))

    def collect(item):
        name, i, arm = item
        raw = jobs[name][i]
        pred = agent.predict(client, sihrd9.MODEL, **build(json.loads(raw), arm))
        pred.update(ordinal=i, arm=arm, job=sha256(raw.encode()).hexdigest())
        verify(pred, i, arm, raw)
        freeze(h1.prediction(out, *item), pred)

    if pending:
        key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
            "OPENAI_API_KEY"
        )
        with OpenAI(api_key=key, timeout=120, max_retries=3) as client:
            collect(pending[0])
            print("First pending response saved", flush=True)
            with ThreadPoolExecutor(workers) as pool:
                tasks = [pool.submit(collect, item) for item in pending[1:]]
                try:
                    for n, task in enumerate(as_completed(tasks), N + 2 - len(pending)):
                        task.result()
                        if n % 30 == 0:
                            print(n, "of", N, flush=True)
                except BaseException:
                    for task in tasks:
                        task.cancel()
                    raise
    paths = [h1.prediction(out, *item) for item in schedule()]
    if len({read(p)["response_id"] for p in paths}) != N:
        raise ValueError("Repeated generation")
    freeze(out / "responses.json", {str(p.relative_to(out)): digest(p) for p in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "db", "base", "prior", "h1", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.out in {p.resolve() for p in (args.h1, args.base, args.prior)}:
        parser.error("Use a new folder")
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "generate":
            generate(args.out, args.workers)
        else:
            from .h456_score import score

            score(args)


if __name__ == "__main__":
    main()
