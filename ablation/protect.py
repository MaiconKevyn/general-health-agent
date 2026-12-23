"""Phase B. Share a single proposal across the frozen phase A queues."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sqlite3
from threading import Event

from healthbench.adapters import digest
from healthbench.components import detection, investigation, protection
from healthbench.correction.config import POLICIES
from . import detect as phase_a, detection_review as checks, investigate as original
from . import investigation_review as v1
from .investigate import require, MODEL, ROOT
from .journal import Client, encode, fingerprint, journal, price, response
from .reconstruct import V1
from .run import provider

STRUCTURAL, PERMISSIVE, PROTECTED = POLICIES
CAP = 0.15
SIZE = 112
DIAGNOSIS = "c200ac833999fed80fb9cd96a1c72979b5a8832b16091a8f7e4a6c8f3148453d"


@dataclass
class Inputs:
    batch: dict
    cases: dict
    queues: dict
    aggregates: dict
    baseline: dict


def archive(folder):
    return closing(
        sqlite3.connect(
            (folder / "journal.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    )


def baseline(folder, samples):
    with archive(folder) as db:
        log = v1.Reader(db)
        records, _ = v1.verify(log, samples)
        require(original.seal(log) == V1, "Unrecognized v1")
    return {
        k: int(k in records and records[k]["choices"][v1.ACTIVE] == "switch")
        for k in samples
    }


def evidence(side, saved):
    if "token" not in side:
        return {}, side["probe"]
    record = saved[side["token"]]
    if record["status"] != "ok":
        return {}, "unavailable"
    return detection.evidence(side["labels"], record["counts"]), "ok"


def context(req, answer, pair, plan, saved, chosen):
    """Only the question, declared names, drafts, hypotheses and categorical flags."""
    payload = json.loads(req["messages"][1]["content"])
    sides = []
    for name, side in zip(("base", "other"), plan["sides"], strict=True):
        obs, status = evidence(side, saved)
        sides.append(
            dict(
                sql=pair[name],
                suspicions=sorted(side["flags"]),
                check=status,
                signals=sorted(obs),
            )
        )
    return dict(
        payload,
        requirements=answer,
        current=sides[chosen],
        alternative=sides[1 - chosen],
    )


def prepare(args):
    samples = original.historical(args.archive)
    chosen = baseline(args.prior, samples)
    requests, cases = phase_a.prepare(args, samples)
    with archive(args.phase_a) as db:
        log = v1.Reader(db)
        require(
            log.get("audit", phase_a.ACTIVE) == phase_a.manifest(requests),
            "Phase A inputs changed",
        )
        generation = phase_a.verify_calls(log, requests)
        require(generation == log.get("seal", "generation"), "Unsealed plans")
        plans, jobs = checks.prepare(log, requests, cases, samples)
        saved = checks.probe_all(args, log, jobs, True)
        decisions = checks.diagnose(plans, saved)
        require(decisions == dict(log.all("diagnosis")), "Changed diagnoses")
        groups = checks.select(decisions)
        checksum = fingerprint(
            [generation, plans, decisions, sorted(saved.items()), list(groups.values())]
        )
        require(
            checksum == DIAGNOSIS == log.get("seal", "diagnosis"), "Changed selection"
        )
        queues = {key: set(v["sorted_keys"][: v["limit"]]) for key, v in groups.items()}
        keys = set.union(*queues.values())
        require(len(keys) == SIZE, "Unexpected queue union")
        batch = {}
        for key in sorted(keys):
            req = requests[key]
            call = log.get("call", key + "/" + fingerprint(req))
            answer = investigation.decode(response(call), req)
            require(plans[key]["valid"], "Ineligible checklist")
            ctx = context(
                req, answer, samples[key][1]["pair"], plans[key], saved, chosen[key]
            )
            require(
                ctx["current"]["sql"] and ctx["alternative"]["sql"], "Missing draft"
            )
            batch[key] = protection.proposal(MODEL, ctx)
            require(len(encode(batch[key]).encode()) <= 20000, "Oversize request")
    return Inputs(batch, cases, queues, saved, chosen)


def manifest(inputs):
    files = [
        "ablation/protect.py",
        "ablation/detection_review.py",
        "ablation/investigation_review.py",
        "ablation/reconstruction_review.py",
        "healthbench/correction/config.py",
        "healthbench/components/protection.py",
        "healthbench/components/reconstruction.py",
        "docs/investigation-v3b.md",
    ]
    return dict(
        protocol=PROTECTED,
        model=MODEL,
        cap=CAP,
        v1=V1,
        diagnosis=DIAGNOSIS,
        requests=fingerprint(inputs.batch),
        files={p: digest(ROOT / p) for p in files},
    )


def verify_calls(log, batch, complete=True):
    expected = {k + "/" + fingerprint(req) for k, req in batch.items()}
    paid = dict(log.all("call"))
    intents = dict(log.all("intent"))
    require(
        paid.keys() == intents.keys() and paid.keys() <= expected, "Unresolved request"
    )
    require(
        all(v["usd"] is not None and v["usd"] == price(v) for v in paid.values())
        and sum(v["usd"] for v in paid.values()) <= CAP,
        "Cost not confirmed",
    )
    if complete:
        require(len(paid) == SIZE, "Incomplete batch")
    return fingerprint([intents, paid])


def collect(log, batch, remote):
    verify_calls(log, batch, False)
    client = Client(log, remote, CAP)
    # 20k serialized bytes, plus envelope and 3072 output tokens at maximum cache write rate.
    client.RESERVE = 0.009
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
            if n % 10 == 0 or n == SIZE:
                print(n, "calls", round(client.spent, 9), "USD", flush=True)

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(task, sorted(batch, key=fingerprint)))
    print("sealed", log.freeze("seal", "generation", verify_calls(log, batch)))


def arguments(actions):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=actions)
    for name in ("archive", "phase-a", "prior", "db", "source", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    if "generate" in actions:
        parser.add_argument("--max-usd", type=float)
    return parser.parse_args()


def main():
    args = arguments(["audit", "generate"])
    with journal(args.out) as log:
        inputs = prepare(args)
        settings = manifest(inputs)
        if args.action == "audit":
            log.freeze("audit", PROTECTED, settings)
            print("audit", fingerprint(settings))
            print("queues", {k: len(v) for k, v in inputs.queues.items()})
            print(
                "union",
                len(inputs.batch),
                "unique",
                len(set(map(fingerprint, inputs.batch.values()))),
                "max bytes",
                max(len(encode(req).encode()) for req in inputs.batch.values()),
            )
            return
        require(
            args.max_usd == CAP and log.get("audit", PROTECTED) == settings,
            "Run matching audit and specify cap",
        )
        with provider(MODEL) as remote:
            collect(log, inputs.batch, remote)


if __name__ == "__main__":
    os.umask(0o077)
    main()
