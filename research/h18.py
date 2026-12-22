"""Review the exact H.14 outputs, without any scoring information."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
from hashlib import sha256
import json
from pathlib import Path

from healthbench import h18 as agent
from healthbench import grounding
from .discovery_score import connection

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
    h17_tables,
    sihrd9,
    sihrd9_score,
)
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h18"
schedule = h2.schedule


def protocol():
    cfg = h2.protocol()
    for p in (
        Path(__file__),
        Path(h78.__file__),
        Path(h10.__file__),
        Path(h14.__file__),
        Path(h2_score.__file__),
        Path(sihrd9_score.__file__),
        Path(__file__).with_name("discovery_score.py"),
    ):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        protocol=digest(STUDY / "protocol.md"),
        baseline=digest(h14_tables.STUDY / "receipts.json"),
        previous=digest(h17_tables.STUDY / "receipts.json"),
    )


def prepare(args):
    h17_tables.verify()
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
    jobs = {}
    keys = {}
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
        batch = read(q)
        if len(batch) != 100:
            raise ValueError("Sample drift")
        for i, (raw, base) in enumerate(zip(read(p), batch, strict=True)):
            keys[n, i] = json.loads(raw)["catalog_id"]
            rec = read(h10.path(args.h14, n, i, "h14"))
            h14.verify(rec, i, base)
        jobs[n] = batch
    cases = h2_score.inputs(args, jobs)
    if len(cases) != 600:
        raise ValueError("Incomplete cohort")
    snapshots = {}
    paths = {}
    for pair, key in keys.items():
        path = cases[pair][2]
        paths[pair] = path
        if path not in snapshots:
            snapshots[path] = cfg["database"] if pair[0] == "sihrd9" else digest(path)
        if (
            key not in old["catalogs"]
            or read(args.h10 / "catalogs" / (key + ".json"))["sources"]["declared"]
            != snapshots[path]
        ):
            raise ValueError("Database drift")
    del cases
    freeze(args.out / "protocol.json", cfg)
    print("Audited 600 inputs", flush=True)

    def inspect(n, i, reader):
        raw = jobs[n][i]
        data = json.loads(raw)
        origin = read(h10.path(args.h14, n, i, "h14"))["sql"]
        identity = sha256(raw.encode()).hexdigest()
        checkpoint = args.out / n / f"probe-{i}.json"
        if not checkpoint.exists():
            draft = grounding.validate_sql(paths[n, i], origin)[0]
            prepared = agent.prepare_job(
                draft=draft,
                dialect=data["dialect"],
                question=data["question"],
                ddl=data["ddl"],
                execute=reader,
            )
            freeze(checkpoint, dict(job=prepared, identity=identity, original=origin))
        saved = read(checkpoint)
        if saved["identity"] != identity or saved["original"] != origin:
            raise ValueError("Probe drift")
        return json.dumps(saved["job"], ensure_ascii=False)

    import duckdb

    with connection(args.db, args.out) as db, ThreadPoolExecutor(6) as pool:

        def duck(query, timeout):
            try:
                return sihrd9_score.execute(db, query, timeout=timeout, series=True)
            except duckdb.Error:
                return None

        tasks = {
            (n, i): pool.submit(inspect, n, i, agent.sqlite_reader(paths[n, i]))
            for n, i in schedule()
            if n != "sihrd9"
        }
        for n, batch in jobs.items():
            for i in range(len(batch)):
                batch[i] = (
                    inspect(n, i, duck) if n == "sihrd9" else tasks[n, i].result()
                )
            freeze(args.out / n / "jobs.json", batch)
            print(n, Counter(json.loads(s)["trigger"] for s in batch), flush=True)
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
            routes=digest(args.out / "routes.json"),
            inputs={n: digest(args.out / n / "jobs.json") for n in jobs},
        ),
    )
    print("600 H.14 outputs verified", flush=True)


def load(out):
    paths = {n: out / n / "jobs.json" for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        protocol(),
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
        h1.verify(record, i, "h18", raw)
    elif record != dict(
        agent.predict(None, sihrd9.MODEL, **job),
        ordinal=i,
        arm="h18",
        job=sha256(raw.encode()).hexdigest(),
    ):
        raise ValueError("Local record drift")
    result = agent.decide(record["review"], job, trigger)
    if any(record[k] != v for k, v in result.items()):
        raise ValueError("Decision drift")


def generate(args):
    out = args.out
    jobs = load(out)
    arm = "h18"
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
            from .h18_score import score

            score(args)
        else:
            generate(args)


if __name__ == "__main__":
    main()
