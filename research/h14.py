"""Review the exact H.10 drafts, without any scoring information."""

import argparse
from contextlib import closing
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
from hashlib import sha256
import json
from pathlib import Path

from healthbench import database, h13, h14 as agent
from healthbench.linking import induction, relations

from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import h1, h2, h2_score, h78, h10, h10_tables, h13_tables, sihrd9
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h14"
schedule = h2.schedule


def protocol():
    cfg = h2.protocol()
    for p in (
        Path(__file__),
        Path(h78.__file__),
        Path(h10.__file__),
        Path(h2_score.__file__),
    ):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h13_tables.STUDY / "receipts.json"),
    )


def graphs(out):
    return {p.stem: digest(p) for p in sorted((out / "relations").glob("*.json"))}


def prepare(args):
    h13_tables.verify()
    cfg = protocol()
    control = read(h13_tables.STUDY / "receipts.json")["config"]
    if (
        read(args.h13 / "config.json") != control
        or control["selection"] != cfg["selection"]
    ):
        raise ValueError("Changed H.13 configuration")
    previous = read(h10_tables.STUDY / "receipts.json")
    old = previous["config"]
    if (
        read(args.h10 / "config.json") != old
        or old["selection"] != cfg["selection"]
        or digest(args.h10 / "h10.json") != previous["manifests"]["h10"]
        or h10.catalogs(args.h10) != old["catalogs"]
        or digest(args.db) != cfg["database"]
    ):
        raise ValueError("Historical drift")
    h10.validate(args.h10, "h10")
    jobs = {}
    ids = set()
    catalogs = {}
    locations = {}
    keys = {}
    for n in h1.DATASETS:
        dest = args.out / n
        dest.mkdir(exist_ok=True)
        p = args.h10 / n / "jobs.json"
        if digest(p) != old["inputs"][n]:
            raise ValueError("H.10 context drift")
        if n != "sihrd9":
            for k in ("audit.json", "dataset.json"):
                freeze(dest / k, read(p.parent / k))
        batch = []
        control_path = args.h13 / n / "jobs.json"
        if digest(control_path) != control["inputs"][n]:
            raise ValueError("Changed H.13 job")
        for i, (raw, baseline) in enumerate(
            zip(read(p), read(control_path), strict=True)
        ):
            original = read(h10.path(args.h10, n, i, "h10"))
            h1.verify(original, i, "h10", raw)
            ids.add(original["response_id"])
            job = json.loads(raw)
            key = job.pop("catalog_id")
            if (
                key not in old["catalogs"]
                or set(job)
                != {
                    "ddl",
                    "question",
                    "reference_time",
                    "dialect",
                    "entries",
                    "evidence",
                }
                or original.get("invalid")
            ):
                raise ValueError("Unexpected draft or context")
            context = dict(job, draft=original["sql"])
            if key not in catalogs:
                catalogs[key] = read(args.h10 / "catalogs" / (key + ".json"))
            if h13.prepare_job(context, catalogs[key]["facts"]) != json.loads(baseline):
                raise ValueError("Unpaired initial draft")
            keys[n, i] = key
            batch.append(json.dumps(context, ensure_ascii=False))
        jobs[n] = batch
    cases = h2_score.inputs(args, jobs)
    if len(ids) != 600 or len(cases) != 600:
        raise ValueError("Wrong cohort")
    for pair, key in keys.items():
        locations.setdefault(key, None if pair[0] == "sihrd9" else cases[pair][2])
    profiles = {}
    counts = Counter()
    for key, path in locations.items():
        spec = catalogs[key]["sources"]
        if spec["declared"] != (digest(path) if path else cfg["database"]):
            raise ValueError("Catalog database drift")
        opened = closing(database.connect(path)) if path else sihrd9.connect(args.db)
        with opened as db:
            names = induction.columns(db, None if path else sihrd9.TABLES)
            if spec["scope"] != agent.catalog.fingerprint(names):
                raise ValueError("Catalog scope drift")
            graph = relations.materialize(args.out / "relations", db, names, key)
            counts.update(e["kind"] for e in graph["edges"])
            profiles[key] = graph
    print(len(profiles), "graphs", dict(counts), flush=True)
    for n, items in jobs.items():
        batch = []
        for i, raw in enumerate(items):
            key = keys[n, i]
            prepared = agent.prepare_job(
                json.loads(raw), catalogs[key]["facts"], profiles[key]
            )
            batch.append(json.dumps(prepared, ensure_ascii=False))
        jobs[n] = batch
        freeze(args.out / n / "jobs.json", batch)
        print(n, Counter(json.loads(x)["trigger"] for x in batch), flush=True)
    routes = {
        n: [agent.route(**json.loads(raw)) for raw in batch]
        for n, batch in jobs.items()
    }
    freeze(args.out / "routes.json", routes)
    print(
        "Scheduled reviews",
        sum(t in agent.ACTIVE for group in routes.values() for t in group),
    )
    freeze(
        args.out / "config.json",
        dict(
            cfg,
            graphs=graphs(args.out),
            routes=digest(args.out / "routes.json"),
            inputs={n: digest(args.out / n / "jobs.json") for n in jobs},
        ),
    )
    print("600 H.10 drafts verified", flush=True)


def load(out):
    paths = {n: out / n / "jobs.json" for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        protocol(),
        graphs=graphs(out),
        routes=digest(out / "routes.json"),
        inputs={n: digest(p) for n, p in paths.items()},
    ):
        raise ValueError("Changed protocol or context")
    jobs = {n: read(p) for n, p in paths.items()}
    if read(out / "routes.json") != {
        n: [agent.route(**json.loads(s)) for s in batch] for n, batch in jobs.items()
    }:
        raise ValueError("Route drift")
    return jobs


def verify(record, i, raw):
    job = json.loads(raw)
    trigger = agent.route(**job)
    if trigger in agent.ACTIVE:
        h1.verify(record, i, "h14", raw)
    elif record != dict(
        agent.predict(None, sihrd9.MODEL, **job),
        ordinal=i,
        arm="h14",
        job=sha256(raw.encode()).hexdigest(),
    ):
        raise ValueError("Local record drift")
    result = agent.decide(record["review"], job, trigger)
    if any(record[k] != v for k, v in result.items()):
        raise ValueError("Decision drift")


def generate(args):
    out = args.out
    jobs = load(out)
    arm = "h14"
    pending = []
    routes = read(out / "routes.json")
    client = None
    active = []
    for n, i in schedule():
        p = h1.prediction(out, n, i, arm)
        raw = jobs[n][i]
        if routes[n][i] in agent.ACTIVE:
            active.append(p)
        if p.exists():
            verify(read(p), i, raw)
        elif routes[n][i] in agent.ACTIVE:
            pending.append((p, i, raw))
        else:
            rec = agent.predict(None, sihrd9.MODEL, **json.loads(raw))
            rec.update(arm=arm, ordinal=i, job=sha256(raw.encode()).hexdigest())
            verify(rec, i, raw)
            freeze(p, rec)

    def collect(item):
        p, i, raw = item
        job = json.loads(raw)
        rec = agent.predict(client, sihrd9.MODEL, **job)
        rec.update(arm=arm, ordinal=i, job=sha256(raw.encode()).hexdigest())
        verify(rec, i, raw)
        freeze(p, rec)

    if pending:
        with h78.provider() as client, ThreadPoolExecutor(args.workers) as pool:
            collect(pending[0])
            print(arm, "first response saved", flush=True)
            tasks = [pool.submit(collect, x) for x in pending[1:]]
            try:
                for j, f in enumerate(
                    as_completed(tasks), len(active) + 2 - len(pending)
                ):
                    f.result()
                    if j % 25 == 0:
                        print(arm, j, "of", len(active), flush=True)
            except BaseException:
                for f in tasks:
                    f.cancel()
                raise
    if len({read(p)["response_id"] for p in active}) != len(active):
        raise ValueError("Duplicate response")
    print(len(active), "reviews and", 600 - len(active), "local decisions", flush=True)
    freeze(out / (arm + ".json"), h10.stamp(out, arm))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("source", "db", "base", "prior", "h10", "h13", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    if args.out in {p.resolve() for p in (args.h13, args.h10, args.base, args.prior)}:
        parser.error("Use a new directory")
    args.out.mkdir(parents=True, exist_ok=True)
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "score":
            from .h14_score import score

            score(args)
        else:
            generate(args)


if __name__ == "__main__":
    main()
