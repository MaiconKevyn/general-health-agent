"""P9.1. Fresh v2 collection with a shared journal and a token budget."""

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


class Meter(parallel_r1.ParallelTransport):
    """All accounting happens under the scheduler gate, including on resume."""

    def __init__(self, log, network, gate, stop):
        super().__init__(log, network)
        self.stop = stop
        self.ready = threading.Condition(gate)
        self.pending = Decimal(0)
        self.spent = Decimal(0)
        if self.attempts != log.count("call"):
            raise RuntimeError("Uncertain delivery. Inspect before resuming.")
        if network:
            for (key,) in log.db.execute("SELECT key FROM events WHERE kind='call'"):
                self.spent += cost(log.get("call", key))

    def complete(self, stage, request):
        if self.provider is None or self.log.get("call", stage) is not None:
            return super().complete(stage, request)
        hold = reserve(request)
        while self.spent + self.pending + hold > CAP:
            if self.stop.is_set() or not self.pending:
                self.stop.set()
                raise store.CallLimit("Token budget exhausted")
            self.ready.wait()
        self.pending += hold
        try:
            record = super().complete(stage, request)
            actual = cost(record)
            self.spent += actual
            if actual > hold:
                raise ValueError("Reservation exceeded")
            return record
        except BaseException:
            self.stop.set()
            raise
        finally:
            self.pending -= hold
            self.ready.notify_all()


def collect(log, client, inputs, hashes, args):
    gate, stop = threading.Lock(), threading.Event()
    net = parallel_r1.Network(client, gate, stop) if client else None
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
        or log.count("call") != log.count("attempt")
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
            finished=time.time(),
        ),
    )


def main():
    args = arguments(["generate", *sys.argv[1:], "--variants", *ARMS], Paper2)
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
    with store.journal(args.out, cfg) as log:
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
