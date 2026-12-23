"""Phase A. One blinded checklist per question shared by two local detectors."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import os
from pathlib import Path
from threading import Event

from evaluation import datasets, sihrd9
from healthbench.adapters import digest
from healthbench.adapters.sqlite import SQLite
from healthbench.components import detection as method
from healthbench.diagnosis.config import DETECTORS
from . import investigate as prior
from .investigate import MODEL, ROOT, require
from .journal import Client, encode, fingerprint, journal, price
from .run import provider

CONTROL, ACTIVE = DETECTORS
CAP = 0.45
N = 600


def prepare(args, samples):
    # Validates every sampled question, snapshot, reference time and original position.
    prior.prepare(args, samples)
    cases = {}
    batch = {}
    schemas = {}
    with closing(sihrd9.database(args.db, args.out)) as duck:
        for d in datasets.NAMES:
            items = datasets.load(d, args.source, args.db)
            for j in range(1, 101):
                key = f"{d}/{j}"
                case = items[samples[key][0]]
                cases[key] = case
                db = duck if case.db == args.db else SQLite(case.db)
                if case.db not in schemas:
                    schemas[case.db] = db.names
                req = method.plan(
                    MODEL,
                    case.question,
                    db.dialect,
                    case.reference_time,
                    schemas[case.db],
                )
                require(len(encode(req).encode()) <= 11000, "Oversize request")
                batch[key] = req
    require(batch.keys() == samples.keys() and len(batch) == N, "Sample mismatch")
    return batch, cases


def manifest(batch):
    files = [
        "ablation/detect.py",
        "healthbench/components/detection.py",
        "healthbench/diagnosis/config.py",
        "docs/investigation-v3a.md",
        "evaluation/datasets.py",
        "evaluation/scorers.py",
        "evaluation/sihrd9.py",
        "healthbench/adapters/__init__.py",
    ]
    return dict(
        protocol=ACTIVE,
        model=MODEL,
        cap=CAP,
        archive=prior.SEAL,
        snapshots=prior.SNAPSHOTS,
        requests=fingerprint(batch),
        inputs=prior.manifest({})["files"],
        runtime=prior.manifest({})["runtime"],
        files={p: digest(ROOT / p) for p in files},
    )


def verify_calls(log, batch, complete=True):
    paid = dict(log.all("call"))
    intents = dict(log.all("intent"))
    expected = {key + "/" + fingerprint(req) for key, req in batch.items()}
    require(
        paid.keys() == intents.keys() and paid.keys() <= expected,
        "Unconfirmed or changed request",
    )
    require(
        all(v["usd"] is not None and price(v) == v["usd"] for v in paid.values())
        and sum(v["usd"] for v in paid.values()) <= CAP,
        "Unverified price",
    )
    if complete:
        require(len(paid) == N, "Incomplete calls")
    return fingerprint([intents, paid])


def collect(log, batch, remote):
    verify_calls(log, batch, False)
    client = Client(log, remote, CAP)
    # <= 11k serialized bytes, envelope, 1536 outputs, longest cache write rate.
    client.RESERVE = 0.005
    stop = Event()

    def task(key):
        with client.gate:
            if stop.is_set():
                return
            try:
                client.create(key, batch[key])
            except BaseException:
                stop.set()
                raise
            n = log.count("call")
            if n % 25 == 0:
                print(n, "calls", round(client.spent, 9), "USD", flush=True)

    with ThreadPoolExecutor(12) as pool:
        list(pool.map(task, sorted(batch, key=fingerprint)))
    print("sealed", log.freeze("seal", "generation", verify_calls(log, batch)))


def arguments(actions):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=actions)
    for name in ("archive", "db", "source", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    if "generate" in actions:
        parser.add_argument("--max-usd", type=float)
    return parser.parse_args()


def main():
    args = arguments(["audit", "generate"])
    samples = prior.historical(args.archive)
    with journal(args.out) as log:
        batch, _ = prepare(args, samples)
        settings = manifest(batch)
        if args.action == "audit":
            log.freeze("audit", ACTIVE, settings)
            print(
                len(batch),
                "plans",
                len(set(map(fingerprint, batch.values()))),
                "unique",
                fingerprint(settings),
                "max bytes",
                max(len(encode(req).encode()) for req in batch.values()),
            )
            return
        require(
            args.max_usd == CAP and log.get("audit", ACTIVE) == settings,
            "Run matching audit and specify cap",
        )
        with provider(MODEL) as remote:
            collect(log, batch, remote)


if __name__ == "__main__":
    os.umask(0o077)
    main()
