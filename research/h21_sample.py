"""Checkpoint H.21 decisions separately from comparison and retrospective scoring."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import os
from pathlib import Path
import threading

from healthbench.prepare import digest
from healthbench.run import read
from . import h21, h21_local, h21_prepare as local, parallel_r1, sihrd9
from .ablation_runner import protocol, store
from .ablation_runner.__main__ import provider

WORKERS = 8


def load(folder, model):
    with store.journal(folder) as log:
        cfg = log.config
        log.check_seal("local")
        if (
            cfg["protocol"] != "h21-local-v1"
            or cfg["model"] != sihrd9.MODEL
            or cfg["local"] != digest(Path(h21_local.__file__))
            or cfg["runner"] != digest(Path(local.__file__))
            or cfg["plan"] != digest(local.STUDY / "protocol.md")
            or cfg["parent"]
            != read(local.h20_sample.STUDY / "receipts.json")["journal"]
            or log.count("stage") != 600
        ):
            raise ValueError("Mismatched local run")
        stages = {
            protocol.case_key(n, i, "h21"): log.get(
                "stage", protocol.case_key(n, i, "h21"), log.identity
            )
            for n, order in cfg["sample_order"].items()
            for i in order
        }
        if (
            len(stages) != 600
            or store.fingerprint([s["pair"] for s in stages.values()]) != cfg["inputs"]
        ):
            raise ValueError("Changed paired inputs")
        settings = dict(
            protocol="h21-v1",
            model=model,
            sample_order=cfg["sample_order"],
            local=log.identity,
            seal=log.get("seal", "local")["digest"],
            plan=cfg["plan"],
            selector=digest(Path(h21.__file__)),
            runner=digest(Path(__file__)),
            transport=digest(Path(parallel_r1.__file__)),
            workers=WORKERS,
            max_calls=sum(s["check"]["route"] == "review" for s in stages.values()),
        )
    return settings, stages


def collect(log, stages, client):
    gate, stop = threading.Lock(), threading.Event()
    net = parallel_r1.Network(client, gate, stop) if client else None
    transport = parallel_r1.ParallelTransport(log, net)
    transport.stop = stop

    def task(key, stage):
        with gate:
            if stop.is_set():
                return
            pred = log.once(
                "prediction",
                key,
                [log.identity, stage],
                lambda: h21.select(
                    stage["pair"],
                    stage["check"],
                    transport.client(key),
                    log.config["model"],
                ),
            )
            if pred["sql"] != stage["pair"]["other" if pred["changed"] else "base"]:
                raise ValueError("Selection drift")
            n = log.count("prediction")
            if n % 100 == 0:
                print(n, "/600", log.count("call"), "reviews", flush=True)

    with ThreadPoolExecutor(WORKERS) as pool:
        futures = [pool.submit(task, k, v) for k, v in stages.items()]
        try:
            for f in as_completed(futures):
                f.result()
        except BaseException:
            stop.set()
            for f in futures:
                f.cancel()
            raise
    if (
        log.count("prediction") != 600
        or not log.count("call") == log.count("attempt") == log.limit
    ):
        raise ValueError("Missing decisions")
    log.seal("generation", ("prediction", "call", "attempt", "intent", "cap"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--local", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--model", choices=("simulation", sihrd9.MODEL), default="simulation"
    )
    args = parser.parse_args()
    cfg, stages = load(args.local, args.model)
    print(args.model, cfg["max_calls"], "reviews", flush=True)
    with (
        store.journal(args.out, cfg) as log,
        parallel_r1.shared(log),
        provider(args.model) as client,
    ):
        collect(log, stages, client)
        print("Sealed", log.identity, flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
