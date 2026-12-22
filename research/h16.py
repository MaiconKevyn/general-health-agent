"""Collect new plans and SQL, then apply the H.14 field review."""

import argparse
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
from hashlib import sha256
import json
from pathlib import Path

from healthbench import database, h14 as review, h16 as agent
from healthbench.linking import cardinality, induction
from healthbench.linking.semantic_catalog import fingerprint

from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import (
    h14,
    h1,
    h2,
    h2_score,
    h78,
    h10,
    h10_tables,
    h14_tables,
    h15_tables,
    sihrd9,
)
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h16"
schedule = h2.schedule


def protocol():
    cfg = h2.protocol()
    for p in (
        Path(__file__),
        Path(h78.__file__),
        Path(h10.__file__),
        Path(h14.__file__),
        Path(h2_score.__file__),
    ):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h15_tables.STUDY / "receipts.json"),
    )


def prepare(args):
    h15_tables.verify()
    cfg = protocol()
    receipt = read(h14_tables.STUDY / "receipts.json")
    control = receipt["config"]
    if (
        read(args.h14 / "config.json") != control
        or control["selection"] != cfg["selection"]
        or digest(args.h14 / "h14.json") != receipt["manifests"]["h14"]
        or h14.graphs(args.h14) != control["graphs"]
        or digest(args.db) != cfg["database"]
    ):
        raise ValueError("Changed H.14 inputs")
    h10.validate(args.h14, "h14")
    old = read(h10_tables.STUDY / "receipts.json")["config"]
    if (
        read(args.h10 / "config.json") != old
        or h10.catalogs(args.h10) != old["catalogs"]
        or old["selection"] != cfg["selection"]
    ):
        raise ValueError("Catalog drift")
    profiles = {}
    for name in control["graphs"]:
        record = read(args.h14 / "relations" / (name + ".json"))
        source = record["source"]
        if (
            record["digest"] != fingerprint([source, record["graph"]])
            or fingerprint(source) != name
        ):
            raise ValueError("Graph drift")
        profiles[source["snapshot"]] = record["graph"]
    jobs = {}
    catalogs = {}
    for n in h1.DATASETS:
        dest = args.out / n
        dest.mkdir(exist_ok=True)
        if n != "sihrd9":
            for k in ("audit.json", "dataset.json"):
                freeze(dest / k, read(args.h14 / n / k))
        p = args.h10 / n / "jobs.json"
        q = args.h14 / n / "jobs.json"
        if digest(p) != old["inputs"][n] or digest(q) != control["inputs"][n]:
            raise ValueError("Context drift")
        batch = []
        for i, (raw, base) in enumerate(zip(read(p), read(q), strict=True)):
            context = json.loads(raw)
            key = context.pop("catalog_id")
            if key not in catalogs:
                catalogs[key] = read(args.h10 / "catalogs" / (key + ".json"))
            if context["question"] != json.loads(base)["question"]:
                raise ValueError("Unpaired question")
            rec = read(h10.path(args.h14, n, i, "h14"))
            h14.verify(rec, i, base)
            batch.append(raw)
        jobs[n] = batch
    cases = h2_score.inputs(args, jobs)
    if len(cases) != 600:
        raise ValueError("Incomplete cohort")
    locations = {}
    for n, items in jobs.items():
        for i, raw in enumerate(items):
            key = json.loads(raw)["catalog_id"]
            path = None if n == "sihrd9" else cases[n, i][2]
            if locations.setdefault(key, path) != path:
                raise ValueError("Changed database binding")
    folder = args.out / "profiles"
    folder.mkdir(exist_ok=True)
    observed = {}
    for key, path in locations.items():
        src = catalogs[key]["sources"]
        if src["declared"] != (digest(path) if path else cfg["database"]):
            raise ValueError("Changed database")
        with (
            closing(database.connect(path)) if path else sihrd9.connect(args.db) as conn
        ):
            names = induction.columns(conn, None if path else sihrd9.TABLES)
            if src["scope"] != fingerprint(names):
                raise ValueError("Changed scope")
            observed[key] = cardinality.discover(conn, names)
        freeze(
            folder / (key + ".json"),
            dict(
                facts=catalogs[key]["facts"],
                graph=profiles[key],
                cardinality=observed[key],
            ),
        )
    for n, items in jobs.items():
        batch = []
        for raw in items:
            ctx = json.loads(raw)
            key = ctx.pop("catalog_id")
            item = agent.prepare_job(ctx, observed[key])
            batch.append(json.dumps(dict(item, catalog_id=key), ensure_ascii=False))
        freeze(args.out / n / "jobs.json", batch)
        print(
            n,
            len(batch),
            "jobs",
            sum(bool(json.loads(x)["cardinality"]["links"]) for x in batch),
            "with links",
            flush=True,
        )
    freeze(
        args.out / "config.json",
        dict(
            cfg,
            profiles=manifest(args.out),
            inputs={n: digest(args.out / n / "jobs.json") for n in jobs},
        ),
    )
    print(len(observed), "profiles, 600 questions verified", flush=True)


def manifest(out):
    return {p.stem: digest(p) for p in sorted((out / "profiles").glob("*.json"))}


def load(out):
    paths = {n: out / n / "jobs.json" for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        protocol(),
        profiles=manifest(out),
        inputs={n: digest(p) for n, p in paths.items()},
    ):
        raise ValueError("Changed protocol or context")
    return {n: read(p) for n, p in paths.items()}


def context(out, raw):
    job = json.loads(raw)
    profile = read(out / "profiles" / (job.pop("catalog_id") + ".json"))
    return job, profile


def review_input(out, n, i, raw):
    first = read(h10.path(out, n, i, "h16draft"))
    h1.verify(first, i, "h16draft", raw)
    job, profile = context(out, raw)
    second = agent.review_job(job, first, profile["facts"], profile["graph"])
    return first, second, json.dumps(second, sort_keys=True, ensure_ascii=False)


def verify(out, n, i, raw, record):
    first, job, serialized = review_input(out, n, i, raw)
    if record.get("draft_hash") != fingerprint(first):
        raise ValueError("Unpaired generation")
    trigger = review.route(**job)
    if trigger in review.ACTIVE:
        h1.verify(record, i, "h16", serialized)
    elif record != stamp(
        review.predict(None, sihrd9.MODEL, **job), i, "h16", serialized, first
    ):
        raise ValueError("Local record drift")
    decision = review.decide(record["review"], job, trigger)
    if any(record[k] != v for k, v in decision.items()):
        raise ValueError("Review drift")
    return first


def stamp(record, i, arm, raw, first=None):
    if first is not None:
        record["draft_hash"] = fingerprint(first)
        if first.get("invalid"):
            record["invalid"] = True
    return dict(record, arm=arm, ordinal=i, job=sha256(raw.encode()).hexdigest())


def generate(args):
    out = args.out
    jobs = load(out)
    pending = []
    for n, i in schedule():
        p = h10.path(out, n, i, "h16")
        raw = jobs[n][i]
        if p.exists():
            verify(out, n, i, raw, read(p))
        else:
            pending.append((n, i, p, raw))

    def collect(item):
        n, i, p, raw = item
        path = h10.path(out, n, i, "h16draft")
        if not path.exists():
            job, _ = context(out, raw)
            first = stamp(
                agent.predict(client, sihrd9.MODEL, **job), i, "h16draft", raw
            )
            h1.verify(first, i, "h16draft", raw)
            freeze(path, first)
        first, job, serialized = review_input(out, n, i, raw)
        result = stamp(
            review.predict(client, sihrd9.MODEL, **job), i, "h16", serialized, first
        )
        verify(out, n, i, raw, result)
        freeze(p, result)

    if pending:
        with h78.provider() as client, ThreadPoolExecutor(args.workers) as pool:
            collect(pending[0])
            print("First pending pair saved", flush=True)
            tasks = [pool.submit(collect, item) for item in pending[1:]]
            try:
                for j, f in enumerate(as_completed(tasks), 602 - len(pending)):
                    f.result()
                    if j % 25 == 0:
                        print(j, "of 600", flush=True)
            except BaseException:
                for f in tasks:
                    f.cancel()
                raise
    ids = []
    for arm in ("h16draft", "h16"):
        for n, i in schedule():
            rec = read(h10.path(out, n, i, arm))
            if arm == "h16draft" or rec["route"] in review.ACTIVE:
                ids.append(rec["response_id"])
        freeze(out / (arm + ".json"), h10.stamp(out, arm))
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate response")
    print("600 generations and", len(ids) - 600, "reviews", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "db", "base", "prior", "h10", "h14", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    if args.out in {p.resolve() for p in (args.h14, args.h10, args.base, args.prior)}:
        parser.error("Use a new directory")
    args.out.mkdir(parents=True, exist_ok=True)
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "score":
            from .h16_score import score

            score(args)
        else:
            generate(args)


if __name__ == "__main__":
    main()
