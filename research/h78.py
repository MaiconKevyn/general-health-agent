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

from healthbench import dictionaries as agent, database
from contextlib import closing
from healthbench.linking import induction
from healthbench.linking.documentation import Dictionary
from healthbench.prepare import FILES
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import h1, h2, h456, h456_tables, h2_score, sample_sets, sihrd9, h78_catalog
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h78"
SEED = 2026122178
N = 600 * len(agent.ARMS)


def schedule():
    rng = random.Random(SEED)
    for name, i in h2.schedule():
        for arm in rng.sample(agent.ARMS, len(agent.ARMS)):
            yield name, i, arm


def protocol():
    cfg = h456.protocol()
    for p in (Path(__file__), Path(h78_catalog.__file__)):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        seed=SEED,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h456.STUDY / "receipts.json"),
        archives={k: FILES[k][1] for k in ("bird.zip", "spider.zip")},
    )


def prepare(args):
    out = args.out
    cfg = protocol()
    h456_tables.verify()
    old = read(h456.STUDY / "receipts.json")["config"]
    if (
        read(args.h456 / "config.json") != old
        or old["selection"] != cfg["selection"]
        or digest(args.db) != cfg["database"]
    ):
        raise ValueError("Previous inputs changed")
    frozen = {}
    for name in h1.DATASETS:
        folder = out / name
        folder.mkdir(exist_ok=True)
        path = args.h456 / name / "jobs.json"
        if digest(path) != old["inputs"][name]:
            raise ValueError("Changed contexts")
        frozen[name] = read(path)
        if name != "sihrd9":
            for key in ("audit.json", "dataset.json"):
                freeze(folder / key, read(path.parent / key))
    h2_score.inputs(args, frozen)
    _, prior = h1.history(args)
    catalogs = {}
    jobs = {}
    for name, items in frozen.items():
        cases, positions = sample_sets.load(name, args.source)
        docs = h78_catalog.public(name) if name in ("bird", "spider") else {}
        indexes = {}
        values = []
        for raw, case, pos in zip(items, cases, positions, strict=True):
            job = json.loads(raw)
            profile = job.pop("profile")
            catalog = dict(ddl=job["ddl"], profile=profile)
            key = sha256(json.dumps(catalog).encode()).hexdigest()
            if key not in catalogs:
                db = (
                    sihrd9.connect(args.db)
                    if name == "sihrd9"
                    else closing(database.connect(case.db))
                )
                with db as conn:
                    catalog["names"] = induction.columns(
                        conn, sihrd9.TABLES if name == "sihrd9" else None
                    )
                catalogs[key] = catalog
            definitions = {}
            if name == "sihrd9":
                definitions = prior[pos]["evidence"]["documentation"]["definitions"]
            elif docs:
                if key not in indexes:
                    names = catalogs[key]["names"]
                    doc = h78_catalog.external(docs[case.db.stem], names)
                    with closing(database.connect(case.db)) as conn:
                        indexes[key] = Dictionary(conn, names, doc)
                definitions = indexes[key].lookup(job["question"])
            values.append(
                dict(
                    job=json.dumps(job, ensure_ascii=False), catalog=key, h7=definitions
                )
            )
        jobs[name] = values
        print(name, len(values), sum(bool(x["h7"]) for x in values), flush=True)
    freeze(out / "catalogs.json", catalogs)
    freeze(out / "inputs.json", jobs)
    freeze(
        out / "plan.json",
        dict(
            cfg,
            catalogs=digest(out / "catalogs.json"),
            inputs=digest(out / "inputs.json"),
        ),
    )
    print(len(catalogs), "schemas", len(parts(out)), "chunks", flush=True)


def parts(out):
    return [
        (key, part)
        for key, c in read(out / "catalogs.json").items()
        for part in induction.chunks(**c)
    ]


def validate(out):
    cfg = dict(
        protocol(),
        catalogs=digest(out / "catalogs.json"),
        inputs=digest(out / "inputs.json"),
    )
    if read(out / "plan.json") != cfg:
        raise ValueError("Changed protocol or inputs")
    return cfg


def provider():
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    return OpenAI(api_key=key, timeout=120, max_retries=3)


def induce(args):
    out = args.out
    cfg = validate(out)
    work = parts(out)
    folder = out / "dictionaries"
    folder.mkdir(exist_ok=True)

    def collect(i):
        _, part = work[i]
        path = folder / f"{i}.json"
        raw = json.dumps(part)
        if not path.exists():
            record = induction.describe(client, sihrd9.MODEL, part)
            freeze(
                path,
                dict(
                    record,
                    arm="catalog",
                    ordinal=i,
                    job=sha256(raw.encode()).hexdigest(),
                ),
            )
        record = read(path)
        h1.verify(record, i, "catalog", raw)
        return record

    with provider() as client, ThreadPoolExecutor(args.workers) as pool:
        records = list(pool.map(collect, range(len(work))))
    if len({r["response_id"] for r in records}) != len(work):
        raise ValueError("Repeated description response")
    hashes = [digest(folder / f"{i}.json") for i in range(len(work))]
    frozen = {}
    docs = {}
    for key in read(out / "catalogs.json"):
        docs[key] = induction.assemble(
            (part, r) for (k, part), r in zip(work, records, strict=True) if k == key
        )
    freeze(out / "induced.json", docs)
    for name, items in read(out / "inputs.json").items():
        cases, _ = sample_sets.load(name, args.source)
        indexes = {}
        jobs = []
        for item, c in zip(items, cases, strict=True):
            key = item["catalog"]
            doc = docs[key]
            if key not in indexes and doc["tables"]:
                db = (
                    sihrd9.connect(args.db)
                    if name == "sihrd9"
                    else closing(database.connect(c.db))
                )
                with db as conn:
                    indexes[key] = Dictionary(conn, doc["tables"], doc)
            item["job"] = json.loads(item["job"])
            item["h8"] = (
                indexes[key].lookup(item["job"]["question"]) if key in indexes else {}
            )
            jobs.append(json.dumps(item, ensure_ascii=False))
        path = out / name / "jobs.json"
        freeze(path, jobs)
        frozen[name] = digest(path)
        print(name, "H.8", sum(bool(x["h8"]) for x in items), flush=True)
    freeze(
        out / "config.json",
        dict(cfg, responses=hashes, induced=digest(out / "induced.json"), jobs=frozen),
    )


def load(out):
    cfg = validate(out)
    hashes = [
        digest(out / "dictionaries" / f"{i}.json") for i in range(len(parts(out)))
    ]
    stamps = {n: digest(out / n / "jobs.json") for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        cfg, responses=hashes, induced=digest(out / "induced.json"), jobs=stamps
    ):
        raise ValueError("Dictionary drift")
    return {n: read(out / n / "jobs.json") for n in h1.DATASETS}


def verify(pred, i, arm, raw):
    h1.verify(pred, i, arm, raw)
    if pred["definitions"] != len(json.loads(raw)[arm]):
        raise ValueError("Coverage drift")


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
        entry = json.loads(raw)
        job = entry["job"]
        transport = (
            sihrd9.dialect_client(client) if job.pop("dialect") == "DuckDB" else client
        )
        pred = agent.predict(
            transport, sihrd9.MODEL, arm=arm, definitions=entry[arm], **job
        )
        pred.update(ordinal=i, arm=arm, job=sha256(raw.encode()).hexdigest())
        verify(pred, i, arm, raw)
        freeze(h1.prediction(out, *item), pred)

    if pending:
        with provider() as client:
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
    parser.add_argument("action", choices=("prepare", "induce", "generate", "score"))
    for key in ("source", "db", "base", "prior", "h456", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    if args.out in {p.resolve() for p in (args.h456, args.base, args.prior)}:
        parser.error("Use a new folder")
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "induce":
            induce(args)
        elif args.action == "generate":
            generate(args.out, args.workers)
        else:
            from .h78_score import score

            score(args)


if __name__ == "__main__":
    main()
