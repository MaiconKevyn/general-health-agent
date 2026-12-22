"""R1 parallel collection. Only provider I/O overlaps. One serialized journal."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack, closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3
import sys
import threading
import time
from types import SimpleNamespace

from healthbench.prepare import digest
from healthbench.run import read
from . import ablation_plan as plan, h78_catalog, sihrd9
from .ablation_runner import protocol, store
from .ablation_runner.__main__ import arguments, provider, status
from .ablation_runner.arms import Question
from .ablation_runner.context import Schema


class Network:
    """Release the local gate only for the blocking request, never during a DB operation."""

    def __init__(self, client, gate, stop):
        self.client = client
        self.gate = gate
        self.stop = stop
        self.chat = SimpleNamespace(completions=self)
        self.peak = self.active = 0
        self.seconds = 0

    def create(self, **request):
        self.active += 1
        self.peak = max(self.peak, self.active)
        started = time.monotonic()
        self.gate.release()
        try:
            return self.client.chat.completions.create(**request)
        except BaseException:
            self.stop.set()
            raise
        finally:
            elapsed = time.monotonic() - started
            self.gate.acquire()
            self.active -= 1
            self.seconds += elapsed


@contextmanager
def shared(log):
    # R1 holds the exclusive writer lock throughout. No transaction straddles I/O.
    original = log.db
    with closing(
        sqlite3.connect(log.folder / "journal.sqlite", check_same_thread=False)
    ) as db:
        db.execute("PRAGMA synchronous=FULL")
        log.db = db
        try:
            yield log
        finally:
            log.db = original


class ParallelTransport(store.Transport):
    def complete(self, stage, request):
        if self.stop.is_set():
            raise InterruptedError("Collection paused")
        return super().complete(stage, request)


def collect(log, client, inputs, hashes, args, workers, source=None):
    gate = threading.Lock()
    stop = threading.Event()
    net = Network(client, gate, stop) if client is not None else None
    transport = ParallelTransport(log, net, args.retry_uncertain, source)
    transport.stop = stop
    cfg = log.config
    total = cfg["expected"]["predictions"]
    versions = read(plan.SPEC / "lock.json")["variants"]
    start = time.monotonic()
    models = {}
    catalog_locks = {}
    docs = {}
    count = 0
    catalog_arms = {"h8", *(f"h{k}" for k in range(10, 20))}
    needs_catalog = bool(set(cfg["arms"]) & catalog_arms)

    def task(name, i, arms):
        nonlocal count
        item = inputs[name][i]
        path = item.path
        with gate:
            if stop.is_set():
                return
            if (name, path) not in models:
                if name not in docs:
                    docs[name] = (
                        h78_catalog.public(name) if name in ("spider", "bird") else {}
                    )
                db = (
                    stack.enter_context(sihrd9.connect(path))
                    if name == plan.SIH
                    else None
                )
                schema = Schema(
                    name, path, hashes[path], args.source, transport, docs[name], db
                )
                if db is not None:
                    definitions = " ".join(schema.external.entries.values()).casefold()
                    if any(c.question.casefold() in definitions for c in inputs[name]):
                        raise ValueError("Question in external definitions")
                models[name, path] = (
                    schema,
                    catalog_locks.setdefault(schema.scope, threading.Lock()),
                )
            schema, induction_lock = models[name, path]
        # Wait for the schema owner outside the journal lock.
        if needs_catalog:
            with induction_lock, gate:
                if stop.is_set():
                    return
                _ = schema.induced
        question = Question(schema, item.question, item.clock)
        identity = store.fingerprint(
            [log.identity, schema.identity, item.question, item.clock]
        )
        preds = {}
        for arm in arms:
            if not protocol.available(name, arm):
                continue
            with gate:
                if stop.is_set():
                    return
                parent = None
                if arm in plan.REUSE:
                    origin, stage = plan.REUSE[arm].split(".")
                    parent = preds[origin][stage]
                key = protocol.case_key(name, i, arm)
                preds[arm] = question.predict(
                    arm, key, parent, [identity, versions[arm]["sha256"], parent]
                )
                count += 1
                if count % 100 == 0 or count == total:
                    print(
                        f"{count}/{total} predictions, {transport.attempts} attempts, {time.monotonic() - start:.1f}s",
                        flush=True,
                    )

    with ExitStack() as stack, ThreadPoolExecutor(workers) as pool:
        futures = [
            pool.submit(task, *job)
            for job in protocol.schedule(cfg["positions"], cfg["arms"], cfg["rep"])
        ]
        try:
            for f in as_completed(futures):
                f.result()
        except BaseException:
            stop.set()
            for f in futures:
                f.cancel()
            raise
    if count != total or log.count("prediction") != total:
        raise ValueError("Incomplete collection")
    log.seal(
        "generation",
        (
            "prediction",
            "call",
            "attempt",
            "intent",
            "stage",
            "mirror",
            "cardinality",
            "cap",
        ),
    )
    log.once(
        "complete",
        "generation",
        log.identity,
        lambda: dict(predictions=total, calls=log.count("call")),
    )
    print(
        json.dumps(
            dict(
                seconds=time.monotonic() - start,
                workers=workers,
                peak=net.peak if net else 0,
                network_s=net.seconds if net else 0,
            )
        ),
        flush=True,
    )


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--workers", type=int, choices=range(1, 33), default=8)
    options, rest = parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    args = arguments(["generate", *rest])
    cfg, inputs, hashes = protocol.preflight(args)
    print(args.model, cfg["expected"], options.workers, flush=True)
    with (
        store.reuse_source(args.reuse_from, cfg) as origin,
        store.journal(args.out, cfg) as log,
        shared(log),
        provider(args.model) as client,
    ):
        # Source journal uses a read-only connection in every worker.
        with ExitStack() as stack:
            if origin:
                db = stack.enter_context(
                    closing(
                        sqlite3.connect(
                            (origin.folder / "journal.sqlite").as_uri() + "?mode=ro",
                            uri=True,
                            check_same_thread=False,
                        )
                    )
                )
                origin = store.Journal(db, origin.folder)
            log.once(
                "parallel",
                str(log.count("parallel")),
                log.identity,
                lambda: dict(
                    workers=options.workers,
                    source=digest(Path(__file__)),
                    start=time.time(),
                ),
            )
            collect(log, client, inputs, hashes, args, options.workers, origin)
    status(args.out)


if __name__ == "__main__":
    os.umask(0o077)
    main()
