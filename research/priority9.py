"""P9.1. Fresh v2 collection with a shared journal and a token budget."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import ExitStack
from decimal import Decimal
import os
from pathlib import Path
import sys
import threading
import time

from healthbench.prepare import digest
from . import h78_catalog, parallel_r1, sihrd9
from .ablation_runner import evaluate, protocol, store
from .ablation_runner.arms import Question
from .ablation_runner.__main__ import arguments, provider
from .paper2 import Paper2, SPEC

ARMS = "c3 d1 h7 h8 h10 h14 h10_nodoc h14_nodoc h14_noind".split()
WORKERS = 24
CAP = Decimal("21")
LIMIT = 45000
PLAN = SPEC / "luna-full/protocol.md"


def cost(record):
    usd = record["usd"]
    if usd is None or not 0 <= usd <= 0.625:
        raise ValueError("Missing or unexpected token price")
    return Decimal(str(usd))


def reserve(request):
    # Short: <=272k input at $0.25/M plus <=128k output at $0.50/M.
    # Allow ample framing overhead beyond the UTF-8 size of these text-only
    # requests. Use the full context ceiling for large payloads.
    return Decimal("0.132" if len(store.encode(request).encode()) < 100000 else "0.625")


# The original timeout may still be billed. Reserve the long-context ceiling.
UNCERTAIN = Decimal("0.625")
ORIGINAL = "f0f6ddb908d9de4a668679d243db41f409714768d629a7377ed0925847121286"


def checkpoint(log):
    kinds = [r[0] for r in log.db.execute("SELECT DISTINCT kind FROM events")]
    return log.contents(kinds)


def approve_one(log, expected):
    """Bind a single manually approved resend to one authenticated journal state."""
    old = log.get("recovery", "0", log.identity)
    runner = digest(Path(__file__))
    if old:
        if old["checkpoint"] != expected or old["runner"] != runner:
            raise ValueError("Changed recovery")
        return
    if checkpoint(log) != expected:
        raise ValueError("Changed checkpoint")
    pending = [
        r[0]
        for r in log.db.execute(
            """SELECT i.key FROM events i WHERE i.kind='intent' AND NOT EXISTS
           (SELECT 1 FROM events c WHERE c.kind='call' AND c.key=i.key)"""
        )
    ]
    if (
        len(pending) != 1
        or log.count("attempt") != log.count("call") + 1
        or log.count("intent") != log.count("attempt")
        or log.db.execute(
            "SELECT count(DISTINCT payload) FROM events WHERE kind='attempt'"
        ).fetchone()[0]
        != log.count("attempt")
    ):
        raise ValueError("Expected one unresolved first attempt")
    stage = pending[0]
    if (
        not log.get("intent", stage)
        or not log.db.execute(
            "SELECT 1 FROM events WHERE kind='attempt' AND payload=?",
            (store.encode(stage),),
        ).fetchone()
    ):
        raise ValueError("Missing original attempt")
    log.put(
        "recovery",
        "0",
        log.identity,
        dict(
            checkpoint=expected,
            runner=runner,
            stage=stage,
            reserve=str(UNCERTAIN),
            authorized_at=time.time(),
        ),
    )


def approve_timeouts(log, expected, retries):
    """Authorize the pending timeout and a bounded number of further timeouts."""
    runner = digest(Path(__file__))
    grant = log.get("recovery", "1", log.identity)
    if grant:
        if (grant["checkpoint"], grant["runner"], grant["limit"]) != (
            expected,
            runner,
            retries,
        ):
            raise ValueError("Changed timeout grant")
        return
    if retries not in (1, 2, 3) or checkpoint(log) != expected:
        raise ValueError("Changed checkpoint or invalid grant")
    first = log.get("recovery", "0", log.identity)
    if not first or log.count("recovery") != 1 or not log.get("call", first["stage"]):
        raise ValueError("Expected the first recovery to be complete")
    pending = [
        r[0]
        for r in log.db.execute(
            """SELECT i.key FROM events i WHERE i.kind='intent' AND NOT EXISTS
           (SELECT 1 FROM events c WHERE c.kind='call' AND c.key=i.key)"""
        )
    ]
    if len(pending) != 1 or log.count("attempt") != log.count("call") + 2:
        raise ValueError("Expected one new unresolved timeout")
    log.put(
        "recovery",
        "1",
        log.identity,
        dict(
            checkpoint=expected,
            runner=runner,
            stage=pending[0],
            reserve=str(UNCERTAIN),
            authorized_at=time.time(),
            limit=retries,
        ),
    )


class ProviderTimeout(Exception):
    """Only an SDK timeout from the live provider can consume a retry."""


class TimeoutNetwork(parallel_r1.Network):
    def create(self, **request):
        from openai import APITimeoutError

        self.active += 1
        self.peak = max(self.peak, self.active)
        started = time.monotonic()
        self.gate.release()
        try:
            return self.client.chat.completions.create(**request)
        except APITimeoutError as exc:
            raise ProviderTimeout("Provider request timed out") from exc
        except BaseException:
            self.stop.set()
            raise
        finally:
            elapsed = time.monotonic() - started
            self.gate.acquire()
            self.active -= 1
            self.seconds += elapsed


class Meter(parallel_r1.ParallelTransport):
    """All accounting happens under the scheduler gate, including on resume."""

    def __init__(self, log, network, gate, stop):
        super().__init__(log, network)
        self.stop = stop
        self.ready = threading.Condition(gate)
        self.pending = Decimal(0)
        self.spent = Decimal(0)
        n = log.count("recovery")
        records = [log.get("recovery", str(i), log.identity) for i in range(n)]
        self.allowed = 1 + records[1]["limit"] if n >= 2 else n
        self.at_risk = UNCERTAIN * n
        self.targets = set()
        if n > self.allowed or self.allowed > 4:
            raise RuntimeError("Retry limit exceeded")
        for stage, count in Counter(r["stage"] for r in records).items():
            attempts = log.db.execute(
                "SELECT count(*) FROM events WHERE kind='attempt' AND payload=?",
                (store.encode(stage),),
            ).fetchone()[0]
            confirmed = log.get("call", stage) is not None
            if attempts != count + int(confirmed):
                raise RuntimeError("Uncertain retry. No additional resend authorized.")
            if not confirmed:
                self.targets.add(stage)
        if self.attempts != log.count("call") + n:
            raise RuntimeError("Uncertain delivery. Inspect before resuming.")
        if network:
            for (key,) in log.db.execute("SELECT key FROM events WHERE kind='call'"):
                self.spent += cost(log.get("call", key))

    def complete(self, stage, request):
        if self.provider is None or self.log.get("call", stage) is not None:
            return super().complete(stage, request)
        hold = reserve(request)
        try:
            while True:
                while self.spent + self.pending + hold + self.at_risk > CAP:
                    if self.stop.is_set() or not self.pending:
                        raise store.CallLimit("Token budget exhausted")
                    self.ready.wait()
                self.retry = bool(
                    self.log.get("intent", stage, [self.log.identity, request])
                )
                if self.retry:
                    if stage not in self.targets:
                        raise RuntimeError("Uncertain delivery outside authorization")
                    self.targets.remove(stage)
                self.pending += hold
                try:
                    record = super().complete(stage, request)
                except ProviderTimeout:
                    # The gate has been reacquired. Record one shared, durable
                    # retry slot before rechecking the budget for the same request.
                    n = self.log.count("recovery")
                    if (
                        self.stop.is_set()
                        or n >= self.allowed
                        or self.attempts >= self.limit
                    ):
                        raise
                    self.log.put(
                        "recovery",
                        str(n),
                        self.log.identity,
                        dict(
                            stage=stage,
                            reserve=str(UNCERTAIN),
                            timeout_at=time.time(),
                            grant="1",
                        ),
                    )
                    self.at_risk += UNCERTAIN
                    self.targets.add(stage)
                    print("Timeout recovery", n, "of", self.allowed - 1, flush=True)
                    continue
                finally:
                    self.pending -= hold
                    self.ready.notify_all()
                actual = cost(record)
                self.spent += actual
                if actual > hold:
                    raise ValueError("Reservation exceeded")
                return record
        except BaseException:
            self.stop.set()
            self.ready.notify_all()
            raise


def collect(log, client, inputs, hashes, args):
    gate, stop = threading.Lock(), threading.Event()
    network = TimeoutNetwork if log.count("recovery") >= 2 else parallel_r1.Network
    net = network(client, gate, stop) if client else None
    transport = Meter(log, net, gate, stop)
    cfg = log.config
    versions = Paper2.versions()
    total = cfg["expected"]["predictions"]
    models, docs = {}, {}
    count = 0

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
                    if name == "sihrd9"
                    else None
                )
                schema = Paper2.schema(
                    name, path, hashes[path], args.source, transport, docs[name], db
                )
                if db is not None:
                    definitions = " ".join(schema.external.entries.values()).casefold()
                    if any(c.question.casefold() in definitions for c in inputs[name]):
                        raise ValueError("Question in external definitions")
                models[name, path] = (schema, threading.Lock())
            schema, owner = models[name, path]
        # The first task per schema prepares induction, even if the first
        # scheduled arm uses a masked catalog. Other workers wait outside gate.
        with owner, gate:
            if stop.is_set():
                return
            _ = schema.induced
        question = Question(schema, item.question, item.clock)
        identity = store.fingerprint(
            [log.identity, schema.identity, item.question, item.clock]
        )
        preds = {}
        for arm in arms:
            if Paper2.unavailable(name, arm):
                continue
            with gate:
                if stop.is_set():
                    return
                parent = None
                if arm in Paper2.reuse:
                    origin, stage = Paper2.reuse[arm].split(".")
                    parent = preds[origin][stage]
                key = protocol.case_key(name, i, arm)
                ctx = [identity, versions[arm]["sha256"], parent]
                preds[arm] = Paper2.predict(question, arm, key, parent, ctx)
                count += 1
                if count % 100 == 0 or count == total:
                    print(
                        time.strftime("%FT%T"),
                        count,
                        total,
                        transport.attempts,
                        f"USD {transport.spent:.6f}",
                        "peak",
                        net.peak if net else 0,
                        flush=True,
                    )

    with ExitStack() as stack, ThreadPoolExecutor(WORKERS) as pool:
        futures = [
            pool.submit(task, *job)
            for job in protocol.schedule(
                cfg["positions"], cfg["arms"], cfg["rep"], Paper2
            )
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
        count != total
        or log.count("prediction") != total
        or log.count("call") != log.count("intent")
        or log.count("call") + log.count("recovery") != log.count("attempt")
    ):
        raise ValueError("Incomplete generation")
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
            "recovery",
        ),
    )
    log.once(
        "complete",
        "generation",
        log.identity,
        lambda: dict(
            predictions=total,
            calls=log.count("call"),
            usd=str(transport.spent),
            uncertain_reserve=str(transport.at_risk),
            finished=time.time(),
        ),
    )


def main():
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--resume-checkpoint")
    parser.add_argument("--timeout-retries", type=int, choices=(1, 2, 3))
    opts, rest = parser.parse_known_args(sys.argv[1:])
    if opts.timeout_retries and not opts.resume_checkpoint:
        parser.error("--timeout-retries requires --resume-checkpoint")
    args = arguments(["generate", *rest, "--variants", *ARMS], Paper2)
    if (
        args.retry_uncertain
        or args.reuse_from
        or args.rep != 1
        or list(args.datasets) != list(protocol.DATASETS)
        or args.max_calls != LIMIT
        or (args.model != "simulation" and args.scope != "full")
    ):
        raise ValueError("Expected the authorized fresh P9.1 protocol")
    cfg, inputs, hashes = protocol.preflight(args, Paper2)
    if args.scope == "full" and cfg["expected"]["predictions"] != 50593:
        raise ValueError("Population drift")
    cfg["p9"] = dict(
        workers=WORKERS,
        usd=str(CAP),
        runner=digest(Path(__file__)),
        parallel=digest(Path(parallel_r1.__file__)),
        plan=digest(PLAN),
    )
    print(args.model, cfg["expected"], flush=True)
    if opts.resume_checkpoint:
        if not (args.out / "journal.sqlite").is_file() or args.model != "gpt-6-luna":
            raise ValueError("Recovery requires the existing Luna journal")
        cfg["p9"]["runner"] = ORIGINAL
    with store.journal(args.out, cfg) as log:
        if opts.timeout_retries:
            approve_timeouts(log, opts.resume_checkpoint, opts.timeout_retries)
        elif opts.resume_checkpoint:
            approve_one(log, opts.resume_checkpoint)
        if not log.get("complete", "generation", log.identity):
            log.put("start", str(log.count("start")), log.identity, time.time())
            with parallel_r1.shared(log), provider(args.model) as client:
                collect(log, client, inputs, hashes, args)
        log.check_seal("generation")
        print("Scoring", time.strftime("%FT%T"), flush=True)
        evaluate.score(log, args, Paper2)
        evaluate.report(log, Paper2)
        print("Finished", time.strftime("%FT%T"), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
