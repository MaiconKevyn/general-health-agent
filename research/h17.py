"""Collect direct SQL with the frozen H.16 evidence, then apply the H.14 field review."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import json
from pathlib import Path

from healthbench import h14 as review, h17 as agent
from healthbench.linking.semantic_catalog import fingerprint

from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import h16, h1, h2, h2_score, h78, h10, h16_tables, sihrd9
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h17"
schedule = h2.schedule


def protocol():
    cfg = h2.protocol()
    for p in (
        Path(__file__),
        Path(h78.__file__),
        Path(h10.__file__),
        Path(h16.__file__),
        Path(h2_score.__file__),
    ):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h16_tables.STUDY / "receipts.json"),
    )


manifest = h16.manifest
context = h16.context
stamp = h16.stamp


def prepare(args):
    h16_tables.verify()
    cfg = protocol()
    control = read(h16_tables.STUDY / "receipts.json")["config"]
    if (
        read(args.h16 / "config.json") != control
        or control["selection"] != cfg["selection"]
        or control["model"] != cfg["model"]
        or control["database"] != cfg["database"]
        or digest(args.db) != cfg["database"]
        or manifest(args.h16) != control["profiles"]
    ):
        raise ValueError("Changed H.16 inputs")
    folder = args.out / "profiles"
    folder.mkdir(exist_ok=True)
    for key in control["profiles"]:
        filename = key + ".json"
        freeze(folder / filename, read(args.h16 / "profiles" / filename))
    if manifest(args.out) != control["profiles"]:
        raise ValueError("Profile drift")
    jobs = {}
    seen = set()
    for n in h1.DATASETS:
        dest = args.out / n
        dest.mkdir(exist_ok=True)
        if n != "sihrd9":
            for name in ("audit.json", "dataset.json"):
                freeze(dest / name, read(args.h16 / n / name))
        source = args.h16 / n / "jobs.json"
        if digest(source) != control["inputs"][n]:
            raise ValueError("Context drift")
        batch = read(source)
        if len(batch) != 100:
            raise ValueError("Wrong sample")
        for raw in batch:
            key = json.loads(raw)["catalog_id"]
            if key not in control["profiles"]:
                raise ValueError("Unknown profile")
            seen.add(key)
            job, profile = context(args.out, raw)
            expected = job.pop("cardinality")
            if (
                agent.prepare_job(job, profile["cardinality"])["cardinality"]
                != expected
            ):
                raise ValueError("Cardinality drift")
        freeze(dest / "jobs.json", batch)
        if digest(dest / "jobs.json") != control["inputs"][n]:
            raise ValueError("Changed H.16 job bytes")
        jobs[n] = batch
    if seen != set(control["profiles"]) or len(h2_score.inputs(args, jobs)) != 600:
        raise ValueError("Cohort drift")
    freeze(
        args.out / "config.json",
        dict(cfg, profiles=control["profiles"], inputs=control["inputs"]),
    )
    print(len(seen), "profiles and 600 H.16 inputs verified", flush=True)


def load(out):
    paths = {n: out / n / "jobs.json" for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        protocol(),
        profiles=manifest(out),
        inputs={n: digest(p) for n, p in paths.items()},
    ):
        raise ValueError("Changed protocol or context")
    return {n: read(p) for n, p in paths.items()}


def review_input(out, n, i, raw):
    first = read(h10.path(out, n, i, "h17draft"))
    h1.verify(first, i, "h17draft", raw)
    job, profile = context(out, raw)
    second = agent.review_job(job, first, profile["facts"], profile["graph"])
    return first, second, json.dumps(second, sort_keys=True, ensure_ascii=False)


def verify(out, n, i, raw, record):
    first, job, serialized = review_input(out, n, i, raw)
    if record.get("draft_hash") != fingerprint(first):
        raise ValueError("Unpaired generation")
    trigger = review.route(**job)
    if trigger in review.ACTIVE:
        h1.verify(record, i, "h17", serialized)
    elif record != stamp(
        review.predict(None, sihrd9.MODEL, **job), i, "h17", serialized, first
    ):
        raise ValueError("Local record drift")
    decision = review.decide(record["review"], job, trigger)
    if any(record[k] != v for k, v in decision.items()):
        raise ValueError("Review drift")
    return first


def generate(args):
    out = args.out
    jobs = load(out)
    pending = []
    for n, i in schedule():
        p = h10.path(out, n, i, "h17")
        raw = jobs[n][i]
        if p.exists():
            verify(out, n, i, raw, read(p))
        else:
            pending.append((n, i, p, raw))

    def collect(item):
        n, i, p, raw = item
        path = h10.path(out, n, i, "h17draft")
        if not path.exists():
            job, _ = context(out, raw)
            first = stamp(
                agent.predict(client, sihrd9.MODEL, **job), i, "h17draft", raw
            )
            h1.verify(first, i, "h17draft", raw)
            freeze(path, first)
        first, job, serialized = review_input(out, n, i, raw)
        result = stamp(
            review.predict(client, sihrd9.MODEL, **job), i, "h17", serialized, first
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
    for arm in ("h17draft", "h17"):
        for n, i in schedule():
            rec = read(h10.path(out, n, i, arm))
            if arm == "h17draft" or rec["route"] in review.ACTIVE:
                ids.append(rec["response_id"])
        freeze(out / (arm + ".json"), h10.stamp(out, arm))
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate response")
    print("600 generations and", len(ids) - 600, "reviews", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "db", "base", "prior", "h16", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    if args.out in {p.resolve() for p in (args.h16, args.base, args.prior)}:
        parser.error("Use a new directory")
    args.out.mkdir(parents=True, exist_ok=True)
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "score":
            from .h17_score import score

            score(args)
        else:
            generate(args)


if __name__ == "__main__":
    main()
