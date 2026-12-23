"""Bounded, paired reconstruction from authenticated H.21 and v1 journals."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from threading import Event

from evaluation import sihrd9
from healthbench.adapters import digest
from healthbench.adapters.sqlite import SQLite
from healthbench.components import reconstruction as component
from healthbench.paired.config import RECONSTRUCTORS
from . import investigate as prior, investigation_review as review
from .investigate import MODEL, CAP, ROOT, require
from .journal import Client, encode, fingerprint, journal, price
from .run import provider

CONTROL, ACTIVE = RECONSTRUCTORS
V1 = "6d181808c37f5359c5e2c6a1142cd5e50646a1568c625283a426504a8fe1a18c"
HISTORY = "aa40056755c5edcec2dd1fff1fa4a0106534a480fbbe44dd9a75339782eb9b3e"


def recover(folder, samples):
    uri = (folder / "journal.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        log = review.Reader(db)
        records, _ = review.verify(log, samples)
        require(prior.seal(log) == V1, "Unexpected v1 seal")
        plans = {
            k.split("/plan/")[0]: json.loads(v["content"])
            for k, v in log.all("call")
            if "/plan/" in k
        }
    require(plans.keys() == records.keys(), "Missing plans")
    return {
        k: (plans[k], v["observation"].get("summary", {"status": "unavailable"}))
        for k, v in records.items()
    }


def requests(args, samples):
    saved = recover(args.prior, samples)
    jobs = prior.prepare(args, samples)
    require(saved.keys() == jobs.keys(), "Review population changed")
    result = {}
    cache = {}
    with closing(sihrd9.database(args.db, args.out)) as duck:
        for i, (key, (path, context, sqls, _)) in enumerate(jobs.items()):
            if path not in cache:
                cache[path] = (
                    duck if context["dialect"] == "DuckDB" else SQLite(path)
                ).names
            declared = component.schema(cache[path], sqls, context["dialect"].lower())
            require(declared, "No matching schema")
            for arm in list(RECONSTRUCTORS)[::-1] if i % 2 else RECONSTRUCTORS:
                req = component.proposal(MODEL, context, declared, *saved[key], arm)
                require(len(encode(req).encode()) <= 36000, "Oversize request")
                result[f"{key}/{arm}"] = req
    require(len(result) == 178, "Unexpected population")
    return result


def manifest(batch):
    files = [
        "ablation/reconstruct.py",
        "ablation/investigation_review.py",
        "healthbench/paired/config.py",
        "healthbench/components/reconstruction.py",
        "docs/investigation-v2.md",
        "evaluation/scorers.py",
        "evaluation/sihrd9.py",
        "evaluation/datasets.py",
    ]
    return dict(
        protocol=ACTIVE,
        model=MODEL,
        cap=CAP,
        base=prior.manifest({}),
        v1=V1,
        outcomes=HISTORY,
        requests=fingerprint(batch),
        files={p: digest(ROOT / p) for p in files},
    )


def seal(log, batch):
    expected = {f"{key}/{fingerprint(req)}" for key, req in batch.items()}
    intents = dict(log.all("intent"))
    paid = dict(log.all("call"))
    require(
        len(expected) == 178 and paid.keys() == intents.keys() == expected,
        "Incomplete requests",
    )
    require(
        all(price(v) is not None and v["usd"] == price(v) for v in paid.values())
        and sum(v["usd"] for v in paid.values()) <= CAP,
        "Unconfirmed cost",
    )
    return fingerprint([intents, paid])


def collect(log, batch, remote):
    client = Client(log, remote, CAP)
    # 36k serialized bytes at the longest cache write rate, plus envelope and 3072 outputs.
    client.RESERVE = 0.012
    require(
        not client.unknown and all(v["usd"] is not None for _, v in log.all("call")),
        "Unconfirmed cost",
    )
    stop = Event()

    def task(item):
        key, req = item
        with client.gate:
            if stop.is_set():
                return
            try:
                client.create(key, req)
            except BaseException:
                stop.set()
                raise
            n = log.count("call")
            if n % 10 == 0 or n == 178:
                print(n, "calls", round(client.spent, 8), "USD", flush=True)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(task, batch.items()))
    print("sealed", log.freeze("seal", "generation", seal(log, batch)))


def arguments(actions):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=actions)
    for name in ("archive", "prior", "db", "source", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    if "generate" in actions:
        parser.add_argument("--max-usd", type=float)
    return parser.parse_args()


def main():
    args = arguments(["audit", "generate"])
    samples = prior.historical(args.archive)
    with journal(args.out) as log:
        batch = requests(args, samples)
        settings = manifest(batch)
        if args.action == "audit":
            log.freeze("audit", ACTIVE, settings)
            print(
                "600 pairs, 89 plans, 178 requests",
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
