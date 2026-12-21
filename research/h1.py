"""Prepare and collect paired one-call temporal plans on the fixed samples."""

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

from healthbench import database, inference, temporal
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from . import sample_local, sample_sets, semantics, sihrd9
from .discovery import verify_record
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h1"
DATASETS = tuple(sample_sets.sample100.QUOTAS)
SEED = 20261221


def controls(name):
    return ("f6" if name == "sihrd9" else "f3", "h1")


def schedule():
    rng = random.Random(SEED)
    for i in rng.sample(range(100), 100):
        for name in rng.sample(DATASETS, len(DATASETS)):
            for arm in rng.sample(controls(name), 2):
                if arm != "f6":
                    yield name, i, arm


def history(args):
    sihrd9.verify(args.base, args.db)
    ddl, data = semantics.load(args.prior)
    receipt = read(semantics.STUDY / "receipts.json")
    config = read(args.prior / "config.json")
    if (
        digest(args.source / "knowledge/sihrd9.yaml") != semantics.DOCUMENT
        or config["control"] != digest(args.base / "config.json")
        or config["audit"] != digest(args.base / "audit.log")
        or receipt["contexts"] != config["jobs"]
        or receipt["protocol"] != config["protocol"]
        or ddl != read(args.base / "schema.json")["ddl"]
    ):
        raise ValueError("Changed F.6 context")
    audit = (args.base / "audit.log").read_text()
    if (
        "400 referências executadas." not in audit
        or "Resultados conferidos com gold_v32.json." not in audit
    ):
        raise ValueError("Missing audit")
    h = sha256()
    for i, arm in semantics.schedule():
        if arm == "f6":
            h.update(digest(args.prior / "predictions/f6" / f"{i}.json").encode())
    if h.hexdigest() != receipt["predictions"]["f6"]:
        raise ValueError("Changed historical predictions")
    return ddl, data["f6"]


def protocol():
    modules = [
        Path(__file__),
        Path(sample_local.__file__),
        Path(sample_sets.__file__),
        Path(sample_sets.sample100.__file__),
        Path(sample_local.transfer.__file__),
        Path(semantics.__file__),
        Path(sihrd9.__file__),
        *sorted((ROOT / "healthbench").rglob("*.py")),
    ]
    return dict(
        model=sihrd9.MODEL,
        seed=SEED,
        protocol=digest(STUDY / "protocol.md"),
        sources={str(p.relative_to(ROOT)): digest(p) for p in modules},
        selection=digest(sample_sets.STUDY / "samples.json"),
        database=(sihrd9.STUDY / "database.sha256").read_text().strip(),
    )


def prepare(args):
    config = protocol()
    if digest(args.db) != config["database"]:
        raise ValueError("Changed database")
    ddl, previous = history(args)
    inputs = {}
    for name in DATASETS:
        folder = args.out / name
        folder.mkdir(exist_ok=True)
        cases, indices = sample_sets.load(name, args.source)
        jobs = []
        if name == "sihrd9":
            audit = digest(args.base / "audit.log")
            for c, i in zip(cases, indices, strict=True):
                job = previous[i]
                if (
                    set(job) != {"question", "evidence"}
                    or job["question"] != c["question"]
                ):
                    raise ValueError("Question drift")
                jobs.append(dict(ddl=ddl, dialect="DuckDB", **job))
        else:
            sample_local.audit(folder, name, cases)
            audit = digest(folder / "audit.json")
            cache = {}
            for c in cases:
                if c.db not in cache:
                    cache[c.db] = (
                        database.schema(c.db),
                        sample_local.context(c.db, "f3"),
                    )
                schema, build = cache[c.db]
                jobs.append(
                    dict(
                        ddl=schema,
                        dialect="SQLite",
                        question=c.question,
                        reference_time=c.reference_time,
                        evidence=build(c.question),
                    )
                )
        path = folder / "jobs.json"
        # Keep the original serialized order of the schema evidence.
        freeze(path, [json.dumps(job, ensure_ascii=False) for job in jobs])
        inputs[name] = dict(jobs=digest(path), audit=audit)
        print(name, len(jobs), flush=True)
    freeze(args.out / "config.json", dict(config, inputs=inputs))


def load(out):
    cfg = read(out / "config.json")
    inputs = cfg.pop("inputs")
    if cfg != protocol():
        raise ValueError("Collection protocol drift")
    jobs = {}
    for name in DATASETS:
        path = out / name / "jobs.json"
        if digest(path) != inputs[name]["jobs"]:
            raise ValueError("Changed evidence")
        jobs[name] = read(path)
        if len(jobs[name]) != 100:
            raise ValueError("Incomplete sample")
    return jobs


def prediction(out, name, i, arm):
    return out / name / f"{arm}-{i}.json"


def verify(pred, i, arm, raw):
    verify_record(pred, i, arm)
    if (
        pred["tier"] not in ("default", "standard")
        or pred["job"] != sha256(raw.encode()).hexdigest()
    ):
        raise ValueError("Unexpected tier or context")


def generate(out, workers):
    jobs = load(out)
    pending = []
    for name, i, arm in schedule():
        path = prediction(out, name, i, arm)
        if path.exists():
            verify(read(path), i, arm, jobs[name][i])
        else:
            pending.append((name, i, arm))

    def collect(item):
        name, i, arm = item
        raw = jobs[name][i]
        kwargs = json.loads(raw)
        if arm == "h1":
            pred = temporal.predict(client, sihrd9.MODEL, **kwargs)
        else:
            pred = inference.predict(client, sihrd9.MODEL, variant="f3", **kwargs)
        pred.update(ordinal=i, arm=arm, job=sha256(raw.encode()).hexdigest())
        save(prediction(out, name, i, arm), pred)
        verify(pred, i, arm, raw)

    if pending:
        key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
            "OPENAI_API_KEY"
        )
        with OpenAI(api_key=key, timeout=120, max_retries=3) as client:
            collect(pending[0])
            print("First response saved", flush=True)
            with ThreadPoolExecutor(workers) as pool:
                futures = [pool.submit(collect, item) for item in pending[1:]]
                try:
                    for n, f in enumerate(as_completed(futures), 1102 - len(pending)):
                        f.result()
                        if n % 25 == 0:
                            print(n, "of 1100", flush=True)
                except BaseException:
                    for f in futures:
                        f.cancel()
                    raise
    paths = [prediction(out, *item) for item in schedule()]
    if len({read(p)["response_id"] for p in paths}) != 1100:
        raise ValueError("Repeated generation")
    freeze(out / "responses.json", {str(p.relative_to(out)): digest(p) for p in paths})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "base", "db", "prior", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--workers", type=int, choices=range(1, 25), default=20)
    args = p.parse_args()
    args.out = private(args.out)
    args.out.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "generate":
            generate(args.out, args.workers)
        else:
            from .h1_score import score

            score(args)


if __name__ == "__main__":
    main()
