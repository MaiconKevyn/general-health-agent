"""Prepare versioned catalogs and collect fresh SQL against frozen D.1 jobs."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import yaml

from healthbench import database, h10 as agent
from healthbench.linking import semantic_catalog as catalog

from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import h1, h2, h2_score, h78, h78_catalog, h9_tables, sihrd9
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h10"
schedule = h2.schedule


def protocol():
    cfg = h2.protocol()
    for p in (
        Path(__file__),
        Path(h78.__file__),
        Path(h78_catalog.__file__),
        Path(h2_score.__file__),
    ):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h9_tables.STUDY / "receipts.json"),
    )


def catalogs(out):
    return {p.stem: digest(p) for p in sorted((out / "catalogs").glob("*.json"))}


def prepare(args):
    h9_tables.verify()
    cfg = protocol()
    old = read(h9_tables.STUDY / "receipts.json")["config"]
    meta = read(h78.STUDY / "receipts.json")["config"]
    if (
        read(args.h9 / "config.json") != old
        or read(args.h78 / "config.json") != meta
        or old["selection"] != cfg["selection"]
        or meta["selection"] != cfg["selection"]
        or digest(args.db) != cfg["database"]
        or any(
            digest(args.h78 / (k + ".json")) != meta[k] for k in ("catalogs", "induced")
        )
    ):
        raise ValueError("Changed snapshot or context")
    schemas = read(args.h78 / "catalogs.json")
    induced = read(args.h78 / "induced.json")
    jobs, keys = {}, {}
    for n in h1.DATASETS:
        dest = args.out / n
        dest.mkdir(exist_ok=True)
        p = args.h9 / n / "jobs.json"
        q = args.h78 / n / "jobs.json"
        if digest(p) != old["inputs"][n] or digest(q) != meta["jobs"][n]:
            raise ValueError("Input drift")
        if n != "sihrd9":
            for k in ("audit.json", "dataset.json"):
                freeze(dest / k, read(p.parent / k))
        jobs[n] = read(p)
        for i, (s, t) in enumerate(zip(jobs[n], read(q), strict=True)):
            record = json.loads(t)
            if record["job"] != json.loads(s):
                raise ValueError("Unpaired jobs")
            keys[n, i] = record["catalog"]
    cases = h2_score.inputs(args, jobs)
    if (
        len(cases) != 600
        or set(keys.values()) != schemas.keys()
        or schemas.keys() != induced.keys()
    ):
        raise ValueError("Wrong cohort")
    print("600 jobs audited", flush=True)
    indexes, ids = {}, {}
    for n in jobs:
        duck = n == "sihrd9"
        docs = h78_catalog.public(n) if n in ("spider", "bird") else {}
        for i in range(100):
            key = keys[n, i]
            if key in indexes:
                continue
            path = cases[n, i][2]
            schema = schemas[key]
            names = schema["names"]
            documented = {}
            if duck:
                documented = yaml.safe_load(
                    (args.source / "knowledge/sihrd9.yaml").read_text()
                )
            elif docs:
                documented = h78_catalog.external(docs[path.stem], names)
            source = (
                sihrd9.connect(args.db) if duck else closing(database.connect(path))
            )
            with source as conn:
                opts = dict(
                    snapshot=cfg["database"] if duck else digest(path),
                    model=cfg["model"],
                    documented=documented,
                    revision=catalog.fingerprint([key, induced[key]]),
                )
                folder = args.out / "catalogs"

                def produce(schema=schema, key=key):
                    return schema["profile"], induced[key]

                ids[key], _ = catalog.materialize(
                    folder, conn, names, produce=produce, **opts
                )
                _, payload = catalog.materialize(
                    folder, conn, names, produce=None, **opts
                )
                indexes[key] = catalog.Catalog(conn, names, payload)
        print(n, len(indexes), "catalogs reopened", flush=True)
    for n, items in jobs.items():
        batch = []
        for i, s in enumerate(items):
            job = json.loads(s)
            key = keys[n, i]
            job["entries"] = indexes[key].lookup(job["question"])
            job["catalog_id"] = ids[key]
            batch.append(json.dumps(job, ensure_ascii=False))
        freeze(args.out / n / "jobs.json", batch)
    freeze(
        args.out / "config.json",
        dict(
            cfg,
            catalogs=catalogs(args.out),
            inputs={n: digest(args.out / n / "jobs.json") for n in jobs},
        ),
    )


def load(out):
    paths = {n: out / n / "jobs.json" for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        protocol(),
        catalogs=catalogs(out),
        inputs={n: digest(p) for n, p in paths.items()},
    ):
        raise ValueError("Changed protocol or context")
    return {n: read(p) for n, p in paths.items()}


def path(out, name, i, arm):
    return h1.prediction(out, name, i, arm)


def stamp(out, arm):
    return {
        str(p.relative_to(out)): digest(p)
        for n, i in schedule()
        for p in [path(out, n, i, arm)]
    }


def validate(out, arm):
    if read(out / (arm + ".json")) != stamp(out, arm):
        raise ValueError("Changed " + arm)


def generate(args):
    out = args.out
    jobs = load(out)
    arm = "h10"
    pending = []
    for n, i in schedule():
        p = path(out, n, i, arm)
        raw = jobs[n][i]
        if p.exists():
            h1.verify(read(p), i, arm, raw)
        else:
            pending.append((p, i, raw))

    def collect(item):
        p, i, raw = item
        job = json.loads(raw)
        job.pop("catalog_id")
        transport = (
            sihrd9.dialect_client(client) if job.pop("dialect") == "DuckDB" else client
        )
        rec = agent.predict(transport, sihrd9.MODEL, **job)
        rec.update(arm=arm, ordinal=i, job=sha256(raw.encode()).hexdigest())
        h1.verify(rec, i, arm, raw)
        freeze(p, rec)

    if pending:
        with h78.provider() as client, ThreadPoolExecutor(args.workers) as pool:
            collect(pending[0])
            print(arm, "first response saved", flush=True)
            tasks = [pool.submit(collect, x) for x in pending[1:]]
            try:
                for j, f in enumerate(as_completed(tasks), 602 - len(pending)):
                    f.result()
                    if j % 25 == 0:
                        print(arm, j, "of 600", flush=True)
            except BaseException:
                for f in tasks:
                    f.cancel()
                raise
    if len({read(path(out, n, i, arm))["response_id"] for n, i in schedule()}) != 600:
        raise ValueError("Duplicate response")
    freeze(out / (arm + ".json"), stamp(out, arm))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "db", "base", "prior", "h78", "h9", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    if args.out in {p.resolve() for p in (args.h9, args.h78, args.base, args.prior)}:
        parser.error("Use a new directory")
    args.out.mkdir(parents=True, exist_ok=True)
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "score":
            from .h10_score import score

            score(args)
        else:
            generate(args)


if __name__ == "__main__":
    main()
