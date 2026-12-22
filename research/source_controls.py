"""Paired v2 source controls with the exact historical catalog facts and graph."""

from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
import json
import os
from pathlib import Path
import threading
from types import SimpleNamespace

from healthbench import database
from healthbench.linking import induction, semantic_catalog
from healthbench.prepare import digest
from healthbench.run import read
from . import h14_tables, parallel_r1, sample_sets, sihrd9
from .ablation_runner import protocol, store, evaluate
from .ablation_runner.__main__ import arguments, provider, status
from .ablation_runner.arms import Question
from .paper2 import Paper2, CONTROLS, SPEC

STUDY = SPEC / "luna-sample"
WORKERS = 24


def indexes(db, names, facts, graph):
    """Do not share retrieval indices or meanings across arms."""
    result = {}
    for attr, omit in (("full", None), ("noind", "inferred"), ("nodoc", "documented")):
        allowed = {
            k: {s: v for s, v in row.items() if s != omit} for k, row in facts.items()
        }
        catalog = semantic_catalog.Catalog(db, names, dict(facts=allowed))
        result[attr] = dict(catalog=(None, allowed, catalog), graph=graph)
    return result


def prepare(args, cfg, inputs, hashes):
    h14_tables.verify()
    sihrd9.verify(args.base, args.db)
    old = {}
    for arm, folder in (("h10", args.h10), ("h14", args.h14)):
        old[arm] = read(
            h14_tables.STUDY.parent / ("2026-12-21-" + arm) / "receipts.json"
        )["config"]
        if (
            read(folder / "config.json") != old[arm]
            or old[arm]["model"] != sihrd9.MODEL
        ):
            raise ValueError("Historical configuration drift")
    if old["h10"]["selection"] != old["h14"]["selection"]:
        raise ValueError("Changed historical sample")
    graphs = {}
    for k, sha in old["h14"]["graphs"].items():
        p = args.h14 / "relations" / (k + ".json")
        if digest(p) != sha:
            raise ValueError("Graph drift")
        payload = read(p)
        graphs[payload["source"]["snapshot"]] = payload["graph"]
    models, jobs = {}, {}
    positions = {}
    for name in cfg["positions"]:
        _, indices = sample_sets.load(name, args.source)
        if sorted(indices) != cfg["positions"][name]:
            raise ValueError("Sample mismatch")
        positions[name] = indices
        path = args.h10 / name / "jobs.json"
        if digest(path) != old["h10"]["inputs"][name]:
            raise ValueError("Changed jobs")
        duck = name == "sihrd9"
        for i, raw in zip(indices, read(path), strict=True):
            job = json.loads(raw)
            item = inputs[name][i]
            key = job.pop("catalog_id")
            entries = job.pop("entries")
            if (job["question"], job["reference_time"]) != (item.question, item.clock):
                raise ValueError("Question or clock drift")
            if key not in models:
                p = args.h10 / "catalogs" / (key + ".json")
                if digest(p) != old["h10"]["catalogs"][key]:
                    raise ValueError("Changed H.10 facts")
                doc = read(p)
                with (
                    sihrd9.connect(args.db)
                    if duck
                    else closing(database.connect(item.path)) as db
                ):
                    names = induction.columns(db, sihrd9.TABLES if duck else None)
                    if semantic_catalog.fingerprint(names) != doc["sources"]["scope"]:
                        raise ValueError("Schema mismatch")
                    models[key] = (
                        doc["sources"]["declared"],
                        indexes(db, names, doc["facts"], graphs[key]),
                    )
            snapshot, views = models[key]
            if (
                snapshot != hashes[item.path]
                or views["full"]["catalog"][2].lookup(item.question) != entries
            ):
                raise ValueError("Changed snapshot or retrieval")
            if (
                name in protocol.plan.CLINICAL
                and views["nodoc"]["catalog"][1] != views["full"]["catalog"][1]
            ):
                raise ValueError("Unexpected documentation")
            mirror = args.base / "catalog.sqlite" if duck else item.path
            jobs[name, i] = (job, views, mirror)
    if len(jobs) != 600 or len(models) != 34 or cfg["expected"]["predictions"] != 1200:
        raise ValueError("Wrong cohort or arms")
    cfg["sample_order"] = positions
    cfg["study"] = dict(
        runner=digest(Path(__file__)),
        parallel=digest(Path(parallel_r1.__file__)),
        protocol=digest(STUDY / "protocol.md"),
        workers=WORKERS,
        mirrored=digest(args.base / "catalog.sqlite"),
        sources={a: store.fingerprint(v) for a, v in old.items()},
    )
    return jobs


def collect(log, client, jobs):
    gate, stop = threading.Lock(), threading.Event()
    net = parallel_r1.Network(client, gate, stop) if client else None
    transport = parallel_r1.ParallelTransport(log, net)
    transport.stop = stop
    cfg = log.config
    versions = Paper2.versions()
    count = 0

    def task(name, i, arms):
        nonlocal count
        job, views, mirror = jobs[name, i]

        def evidence(question):
            if question != job["question"]:
                raise ValueError("Mismatched evidence")
            return job["evidence"]

        shared = dict(
            duck=True if name == "sihrd9" else None,
            ddl=job["ddl"],
            dialect=job["dialect"],
            mirror=mirror,
            transport=transport,
            log=log,
            builder=SimpleNamespace(build=evidence),
        )
        masked = {k: SimpleNamespace(**shared, **views[k]) for k in ("nodoc", "noind")}
        question = Question(
            SimpleNamespace(**shared, **masked), job["question"], job["reference_time"]
        )
        preds = {}
        for arm in arms:
            if Paper2.unavailable(name, arm):
                continue
            with gate:
                if stop.is_set():
                    return
                parent = preds["h10_nodoc"]["raw"] if arm == "h14_nodoc" else None
                key = protocol.case_key(name, i, arm)
                ctx = [log.identity, versions[arm]["sha256"], key, parent]
                preds[arm] = Paper2.predict(question, arm, key, parent, ctx)
                count += 1
                if count % 50 == 0:
                    print(
                        count,
                        "/ 1200 predictions,",
                        transport.attempts,
                        "attempts",
                        flush=True,
                    )

    with ThreadPoolExecutor(WORKERS) as pool:
        futures = [
            pool.submit(task, *j)
            for j in protocol.schedule(cfg["positions"], cfg["arms"], 1, Paper2)
        ]
        try:
            for f in as_completed(futures):
                f.result()
        except BaseException:
            stop.set()
            for f in futures:
                f.cancel()
            raise
    if (
        count != 1200
        or log.count("prediction") != count
        or log.count("call") != log.count("attempt")
    ):
        raise ValueError("Incomplete generation")
    log.seal("generation", ("prediction", "call", "attempt", "intent", "stage", "cap"))
    log.once(
        "complete",
        "generation",
        log.identity,
        lambda: dict(predictions=count, calls=log.count("call")),
    )


def main():
    import argparse

    parser = argparse.ArgumentParser(add_help=False)
    for name in ("base", "h10", "h14"):
        parser.add_argument("--" + name, required=True, type=Path)
    folders, rest = parser.parse_known_args()
    args = arguments(rest, Paper2)
    if (
        args.action not in ("check", "generate", "score")
        or args.reuse_from
        or args.retry_uncertain
    ):
        parser.error(
            "Expected check, generate or score without external reuse or blind retries"
        )
    if args.max_calls and args.max_calls > 1800:
        parser.error("1800 attempts maximum")
    args.scope = "development"
    args.variants = list(CONTROLS)
    if args.rep != 1 or list(args.datasets) != list(protocol.DATASETS):
        parser.error("Requires the original six samples")
    vars(args).update(vars(folders))
    if args.action == "score":
        with store.journal(args.out) as log:
            args.model = log.config["model"]
            args.max_calls = log.config["max_calls"]
    cfg, inputs, hashes = protocol.preflight(args, Paper2)
    jobs = prepare(args, cfg, inputs, hashes)
    print(
        args.action,
        args.model,
        cfg["expected"],
        "600 matched historical inputs",
        flush=True,
    )
    if args.action == "check":
        return
    with store.journal(args.out, cfg) as log:
        if args.action == "generate":
            with parallel_r1.shared(log), provider(args.model) as client:
                collect(log, client, jobs)
        else:
            evaluate.score(log, args, Paper2)
            evaluate.report(log, Paper2)
    status(args.out)


if __name__ == "__main__":
    os.umask(0o077)
    main()
