"""Paired observation experiment on the authenticated H.21 disagreements."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import threading
from time import monotonic

import duckdb
import sqlglot

from evaluation import datasets, scorers, sihrd9
from healthbench.adapters import QueryError, digest
from healthbench.adapters.sqlite import SQLite
from healthbench.components import investigation as inv
from healthbench.config import PAIR_SELECTORS
from .journal import Client, encode, fingerprint, journal
from .replay import Journal as Archive, MODEL
from .run import provider

ROOT = datasets.ROOT
LOCAL = "fb96d988af44702bd78ac193bba832863215c28c36ddb2aea511f9c6aed8ea53"
SEAL = "fb959fbc80b1e16b7c4bf64a8f1661cd218ae23afea4879a1bbec363d433107a"
SNAPSHOTS = "4ba695f095f2c808cf828563974ddefedf974013021d8d08641385d486b67ef0"
CAP = 0.25
PROTOCOL = "investigation-v1"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def historical(folder):
    """Authenticate all input rows, including the 511 that will bypass review."""
    archive = Archive(folder)
    with closing(archive.db):
        require(archive.identity == LOCAL, "H.21 local journal mismatch")
        cfg = archive.payload("config", "r1")
        h = sha256()
        stages = {}
        for key, ctx, raw, checksum in archive.db.execute(
            "select key,context,payload,digest from events where kind='stage' order by key"
        ):
            require(
                fingerprint(["stage", key, ctx, raw]) == checksum, "Corrupt H.21 stage"
            )
            h.update(checksum.encode())
            stages[key] = json.loads(raw)
        require(h.hexdigest() == SEAL and len(stages) == 600, "Unsealed pairs")
    samples = {}
    for name, positions in cfg["sample_order"].items():
        for ordinal, i in enumerate(positions, 1):
            samples[f"{name}/{ordinal}"] = (i, stages[f"{name}/{i}/h21"])
    require(
        fingerprint([s["pair"] for _, s in samples.values()]) == cfg["inputs"],
        "Wrong order",
    )
    require(
        sum(s["check"]["route"] == "review" for _, s in samples.values()) == 89,
        "Wrong scope",
    )
    return samples


def normalize(case, sql):
    # Apply the frozen clock and dialect conventions before probing, never a scorer.
    if case.dataset in datasets.DRIVE:
        return scorers.ehrsql22()[0](sql, current_time=case.reference_time)
    if case.dataset == "ehrsql":
        return scorers.upstream()[2].post_process_sql(sql)
    if case.dataset == "spider":
        spider = scorers.upstream()[0]
        return spider.replace_cur_year(spider.postprocess(sql))
    return sql


def prepare(args, samples):
    jobs = {}
    snapshots = {}
    for name in datasets.NAMES:
        cases = datasets.load(name, args.source, args.db)
        for ordinal, i in enumerate(datasets.sample(name, cases), 1):
            case = cases[i]
            key = f"{name}/{ordinal}"
            position, stage = samples[key]
            pair, check = stage["pair"], stage["check"]
            require(
                position == i
                and case.question == pair["question"]
                and pair["clock"] == case.reference_time,
                "Changed case or clock",
            )
            if case.db not in snapshots:
                snapshots[case.db] = digest(case.db)
            if check["route"] != "review":
                continue
            context = inv.options(pair, check)
            # The prompts retain the historical SQL. Only the local adapter sees normalization.
            sqls = [normalize(case, context[s]["sql"]) for s in "AB"]
            req = inv.planning(MODEL, context)
            fields = json.loads(req["messages"][1]["content"])["fields"]
            dialect = context["dialect"].lower()
            for side, stmt in zip("AB", sqls, strict=True):
                require(
                    list(map(str.casefold, inv.menu(stmt, dialect)))
                    == list(map(str.casefold, fields[side])),
                    "Adapter changed selectable identifiers",
                )
            require(len(encode(req).encode()) <= 22000, "Oversize request")
            jobs[key] = (case.db, context, sqls, pair["reverse"])
    require(
        fingerprint(sorted(snapshots.values())) == SNAPSHOTS,
        "Changed database snapshot",
    )
    require(len(jobs) == 89, "Wrong review count")
    return jobs


def manifest(jobs):
    files = [
        "ablation/investigate.py",
        "ablation/journal.py",
        "healthbench/config.py",
        "healthbench/components/investigation.py",
        "healthbench/adapters/sqlite.py",
        "healthbench/adapters/duckdb.py",
        "docs/investigation-v1.md",
        "requirements.txt",
    ]
    return dict(
        protocol=PROTOCOL,
        model=MODEL,
        cap=CAP,
        archive=SEAL,
        databases=SNAPSHOTS,
        requests=fingerprint({k: j[1:] for k, j in jobs.items()}),
        files={p: digest(ROOT / p) for p in files},
        runtime=[sqlite3.sqlite_version, duckdb.__version__, sqlglot.__version__],
    )


def observe(database, sqls, plan):
    if not plan:
        return {"status": "no_plan"}
    start = monotonic()
    try:
        query = inv.probe_sql(database.dialect.lower(), sqls, plan)
        rows = database.execute(query, timeout=30)
        value = inv.summarize(plan["tool"], rows)
        result = dict(status="ok", summary=value)
    except (
        QueryError,
        ValueError,
        OverflowError,
        TimeoutError,
        sqlite3.Error,
        duckdb.Error,
        sqlglot.errors.SqlglotError,
    ) as exc:
        result = dict(status="unavailable", reason=type(exc).__name__)
    return dict(result, seconds=monotonic() - start)


def decisions(model, context, reverse, ask, probe):
    """The two requests have fresh contexts and share only the pre-observation plan."""
    plan = ask("plan", inv.planning(model, context))
    reading = probe(plan)
    visible = reading.get("summary", {"status": "unavailable"})
    result = {}
    for arm in PAIR_SELECTORS:
        req = inv.judging(model, context, plan, visible, arm)
        answer = ask(arm, req)
        result[arm] = inv.decide(context, answer, reverse)
    return result


def seal(log):
    kinds = ("intent", "call", "observation", "decision")
    require(
        [log.count(k) for k in kinds] == [267, 267, 89, 89], "Incomplete paired run"
    )
    return fingerprint({k: list(log.all(k)) for k in kinds})


def collect(log, jobs, remote, out):
    client = Client(log, remote, CAP)
    # Upper bound per outstanding request: <=22k serialized bytes plus envelope,
    # 3072 completion tokens, even at the 12-hour cache write rate.
    client.RESERVE = 0.01
    require(
        not client.unknown and all(v["usd"] is not None for _, v in log.all("call")),
        "Unconfirmed cost",
    )
    stop = threading.Event()
    db_lock = threading.Lock()
    (out / "spill").mkdir(exist_ok=True)
    with closing(
        sihrd9.database(
            next(v[0] for v in jobs.values() if v[1]["dialect"] == "DuckDB"), out
        )
    ) as duck:

        def task(item):
            key, (path, context, sqls, reverse) = item

            def ask(stage, req):
                with client.gate:
                    if stop.is_set():
                        raise RuntimeError("Collection halted")
                    require(len(encode(req).encode()) <= 22000, "Oversize request")
                    reply = client.create(f"{key}/{stage}", req)
                    return inv.decode(reply, req)

            def probe(plan):
                with client.gate:
                    prior = log.get("observation", key)
                if prior is not None:
                    return prior
                if context["dialect"] == "DuckDB":
                    with db_lock:
                        record = observe(duck, sqls, plan)
                else:
                    record = observe(SQLite(path), sqls, plan)
                with client.gate:
                    return log.put("observation", key, record)

            try:
                result = decisions(MODEL, context, reverse, ask, probe)
                with client.gate:
                    log.freeze("decision", key, result)
                    n = log.count("decision")
                    if n % 10 == 0 or n == 89:
                        print(
                            n,
                            "pairs",
                            log.count("call"),
                            "calls",
                            round(client.spent, 6),
                            "USD",
                            flush=True,
                        )
            except BaseException:
                stop.set()
                raise

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(task, jobs.items()))
    print("sealed", log.freeze("seal", "generation", seal(log)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["audit", "generate"])
    for name in ("archive", "out", "source", "db"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--max-usd", type=float)
    args = parser.parse_args()
    samples = historical(args.archive)
    jobs = prepare(args, samples)
    settings = manifest(jobs)
    with journal(args.out) as log:
        if args.action == "audit":
            log.freeze("audit", PROTOCOL, settings)
            print("600 pairs, 89 disagreements, 267 requests", fingerprint(settings))
            return
        require(
            args.max_usd == CAP and log.get("audit", PROTOCOL) == settings,
            "Run matching audit and specify cap",
        )
        with provider(MODEL) as remote:
            collect(log, jobs, remote, args.out)


if __name__ == "__main__":
    os.umask(0o077)
    main()
