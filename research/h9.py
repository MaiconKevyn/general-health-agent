"""Freeze the D.1 jobs, collect H.9 checks, probe locally, then collect SQL."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import fcntl
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from healthbench import database, h9 as agent
from healthbench.linking import probes
from healthbench.linking.induction import columns
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import h1, h2, h2_score, h78, h78_tables, sample_sets, sihrd9
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-h9"
schedule = h2.schedule


def protocol():
    cfg = h2.protocol()
    for p in (Path(__file__), Path(h78.__file__), Path(h2_score.__file__)):
        cfg["sources"][str(p.relative_to(ROOT))] = digest(p)
    return dict(
        cfg,
        protocol=digest(STUDY / "protocol.md"),
        previous=digest(h78.STUDY / "receipts.json"),
    )


def prepare(args):
    h78_tables.verify()
    cfg = protocol()
    old = read(h78.STUDY / "receipts.json")["config"]
    if (
        read(args.h78 / "config.json") != old
        or old["selection"] != cfg["selection"]
        or digest(args.db) != cfg["database"]
    ):
        raise ValueError("Historical batch or database changed")
    jobs = {}
    for name in h1.DATASETS:
        dest = args.out / name
        dest.mkdir(exist_ok=True)
        path = args.h78 / name / "jobs.json"
        if digest(path) != old["jobs"][name]:
            raise ValueError("Input drift")
        if name != "sihrd9":
            for k in ("audit.json", "dataset.json"):
                freeze(dest / k, read(path.parent / k))
        jobs[name] = []
        for s in read(path):
            job = json.loads(s)["job"]
            if set(job) != {
                "ddl",
                "question",
                "dialect",
                "reference_time",
                "evidence",
            } or set(job["evidence"] or {}) - {"candidate_database_values"}:
                raise ValueError("Unexpected context")
            jobs[name].append(json.dumps(job, ensure_ascii=False))
        freeze(dest / "jobs.json", jobs[name])
    if len(h2_score.inputs(args, jobs)) != 600:
        raise ValueError("Wrong cohort")
    freeze(
        args.out / "config.json",
        dict(cfg, inputs={n: digest(args.out / n / "jobs.json") for n in jobs}),
    )
    print("600 D.1 jobs audited", flush=True)


def load(out):
    paths = {n: out / n / "jobs.json" for n in h1.DATASETS}
    if read(out / "config.json") != dict(
        protocol(), inputs={n: digest(p) for n, p in paths.items()}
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


def probe(args):
    out = args.out
    jobs = load(out)
    validate(out, "plan")
    sihrd9.verify(args.base, args.db)
    for n in h1.DATASETS:
        cases, _ = sample_sets.load(n, args.source)
        for i, c in enumerate(cases):
            dest = path(out, n, i, "checks")
            p = path(out, n, i, "plan")
            plan = read(p)
            h1.verify(plan, i, "plan", raw_job(out, n, i, "plan", jobs[n][i]))
            if not dest.exists():
                if n == "sihrd9":
                    with sihrd9.connect(args.db) as db:
                        result = probes.inspect(
                            db, columns(db, sihrd9.TABLES), plan["tests"]
                        )
                else:
                    with closing(database.connect(c.db)) as db:
                        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8_000_000)
                        result = probes.inspect(db, columns(db), plan["tests"])
                freeze(dest, dict(result, plan=digest(p)))
            if read(dest)["plan"] != digest(p):
                raise ValueError("Stale checks")
        print(n, "checked", flush=True)
    freeze(out / "checks.json", stamp(out, "checks"))


def raw_job(out, n, i, arm, raw):
    if arm == "plan":
        j = json.loads(raw)
        job = {k: j[k] for k in ("ddl", "question", "dialect")}
    else:
        job = dict(json.loads(raw), facts=read(path(out, n, i, "checks"))["facts"])
    return json.dumps(job, ensure_ascii=False)


def generate(args, arm):
    out = args.out
    jobs = load(out)
    if arm == "h9":
        validate(out, "plan")
        validate(out, "checks")
    pending = []
    for n, i in schedule():
        p = path(out, n, i, arm)
        raw = raw_job(out, n, i, arm, jobs[n][i])
        if p.exists():
            h1.verify(read(p), i, arm, raw)
        else:
            pending.append((p, i, raw))

    def collect(item):
        p, i, raw = item
        job = json.loads(raw)
        if arm == "plan":
            rec = agent.plan(client, sihrd9.MODEL, **job)
        else:
            transport = (
                sihrd9.dialect_client(client)
                if job.pop("dialect") == "DuckDB"
                else client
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
    arms = ["plan"] if arm == "plan" else ["plan", "h9"]
    if len(
        {read(path(out, n, i, k))["response_id"] for n, i in schedule() for k in arms}
    ) != 600 * len(arms):
        raise ValueError("Duplicate response")
    freeze(out / (arm + ".json"), stamp(out, arm))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("prepare", "plan", "probe", "generate", "score")
    )
    for key in ("source", "db", "base", "prior", "h78", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=range(1, 25), default=24)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    args.out = private(args.out)
    if args.out in {p.resolve() for p in (args.h78, args.base, args.prior)}:
        parser.error("Use a new directory")
    args.out.mkdir(parents=True, exist_ok=True)
    lock = ".score.lock" if args.action == "score" else ".lock"
    with (args.out / lock).open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            prepare(args)
        elif args.action == "probe":
            probe(args)
        elif args.action == "score":
            from .h9_score import score

            score(args)
        else:
            generate(args, "plan" if args.action == "plan" else "h9")


if __name__ == "__main__":
    main()
