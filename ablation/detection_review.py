"""Blind paired diagnosis, read-only aggregate checks and late linkage to frozen scores."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import json
import os
import sqlite3
from time import monotonic

import duckdb
from sqlglot.errors import SqlglotError

from evaluation import sihrd9
from healthbench.adapters import QueryError
from healthbench.adapters.sqlite import SQLite
from healthbench.components import detection as method, investigation
from . import detect as study, report
from .detect import ACTIVE, DETECTORS
from .investigate import require
from .journal import fingerprint, journal, response

ERRORS = (
    ValueError,
    QueryError,
    ArithmeticError,
    TimeoutError,
    RuntimeError,
    sqlite3.Error,
    duckdb.Error,
    SqlglotError,
)


def checked(log, kind, key, value, verify):
    if verify:
        require(log.get(kind, key) == value, "Different " + kind)
    else:
        log.freeze(kind, key, value)


def observe(database, sql):
    start = monotonic()
    try:
        rows = database.execute(sql, timeout=5)
        require(len(rows) == 1, "Expected one aggregate")
        return dict(status="ok", counts=list(rows[0]), seconds=monotonic() - start)
    except ERRORS as exc:
        return dict(status=type(exc).__name__, seconds=monotonic() - start)


def inspect(case, sql, dialect, req, jobs):
    if not req:
        return dict(flags={}, probe="no_plan")
    try:
        normalized = study.prior.normalize(case, sql) if sql else None
        flags, tasks = method.inspect(normalized, dialect, req)
    except ERRORS:
        return dict(flags={"unsupported": 1}, probe="unsupported")
    if not tasks:
        return dict(flags=flags, probe="no_test")
    try:
        item = method.probe(normalized, dialect, tasks)
    except ERRORS:
        item = None
    if not item:
        return dict(flags=flags, probe="no_scope")
    query, labels = item
    identity = fingerprint([str(case.db), query])
    jobs[identity] = (case.db, query)
    return dict(flags=flags, probe="requested", token=identity, labels=labels)


def prepare(log, batch, cases, samples):
    plans = {}
    jobs = {}
    for key, request in batch.items():
        token = fingerprint(request)
        call = log.get("call", f"{key}/{token}")
        answer = investigation.decode(response(call), request)
        payload = json.loads(request["messages"][1]["content"])
        req = method.requirements(payload["question"], payload["declared"], answer)
        pair = samples[key][1]["pair"]
        sides = [
            inspect(cases[key], pair[side], payload["dialect"].lower(), req, jobs)
            for side in ("base", "other")
        ]
        plans[key] = dict(
            tie=token,
            valid=bool(req),
            dropped=req["dropped"] if req else 0,
            sides=sides,
        )
    return plans, jobs


def probe_all(args, log, jobs, verify):
    saved = dict(log.all("aggregate"))
    require(saved.keys() <= jobs.keys(), "Unexpected probe")
    if verify:
        require(saved.keys() == jobs.keys(), "Missing probe")
        return saved
    missing = [key for key in jobs if key not in saved]
    print(len(jobs), "unique probes", len(missing), "pending", flush=True)
    with closing(sihrd9.database(args.db, args.out)) as duck:

        def run(key):
            path, sql = jobs[key]
            return observe(duck if path == args.db else SQLite(path), sql)

        # Keep a single worker on the shared DuckDB connection.
        with ThreadPoolExecutor(1) as one, ThreadPoolExecutor(4) as pool:
            futures = {
                key: (one if jobs[key][0] == args.db else pool).submit(run, key)
                for key in missing
            }
            by_future = {v: k for k, v in futures.items()}
            for f in as_completed(by_future):
                key = by_future[f]
                saved[key] = log.freeze("aggregate", key, f.result())
                if len(saved) % 50 == 0:
                    print(len(saved), "probes complete", flush=True)
    return saved


def diagnose(plans, saved):
    diagnoses = {}
    for key, plan in plans.items():
        evidence = []
        for side in plan["sides"]:
            observed = {}
            if "token" in side:
                data = saved[side["token"]]
                if data["status"] == "ok":
                    observed = method.evidence(side["labels"], data["counts"])
            evidence.append((side["flags"], observed))
        diagnoses[key] = dict(
            tie=plan["tie"],
            **{arm: list(method.risk(evidence, arm)) for arm in DETECTORS},
        )
    return diagnoses


def rank(diagnoses, arm):
    return sorted(
        diagnoses,
        key=lambda k: (
            -diagnoses[k][arm][0],
            -diagnoses[k][arm][1],
            diagnoses[k]["tie"],
        ),
    )


def select(diagnoses):
    groups = {}
    for cohort, names, limit in (
        ("health", report.HEALTH, 70),
        ("all", report.DATASETS, 89),
    ):
        pool = {key: v for key, v in diagnoses.items() if key.split("/")[0] in names}
        require(len(pool) == 100 * len(names), "Unmatched cohort")
        for arm in DETECTORS:
            order = rank(pool, arm)
            groups[cohort, arm] = dict(sorted_keys=order, limit=limit)
    return groups


def main():
    args = study.arguments(["score", "verify"])
    verify = args.action == "verify"
    samples = study.prior.historical(args.archive)
    with journal(args.out) as log:
        batch, cases = study.prepare(args, samples)
        require(log.get("audit", ACTIVE) == study.manifest(batch), "Changed inputs")
        generation = study.verify_calls(log, batch)
        require(generation == log.get("seal", "generation"), "Unsealed requests")
        plans, jobs = prepare(log, batch, cases, samples)
        saved = probe_all(args, log, jobs, verify)
        decisions = diagnose(plans, saved)
        for k, v in decisions.items():
            checked(log, "diagnosis", k, v, verify)
        require(log.count("diagnosis") == 600, "Unexpected cases")
        groups = select(decisions)
        checksum = fingerprint(
            [generation, plans, decisions, sorted(saved.items()), list(groups.values())]
        )
        checked(log, "seal", "diagnosis", checksum, verify)
        print("1200 diagnostic scores sealed", checksum, flush=True)
        # The first access to outcome files happens after freezing both rankings.
        from .detection_results import publish

        publish(samples, decisions, groups, plans, saved, dict(log.all("call")), verify)


if __name__ == "__main__":
    os.umask(0o077)
    main()
