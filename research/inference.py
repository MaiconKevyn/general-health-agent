"""Prepare frozen contexts and collect independent, resumable F-arm generations."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
from hashlib import sha256
import os
from pathlib import Path
import random
import time

from dotenv import dotenv_values
from openai import APIError, OpenAI

from healthbench.inference import predict, VARIANTS
from healthbench.linking.contrasts import contrasts
from . import discovery as prior
from .discovery import control, prediction, verify_record
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from . import sihrd9 as adapter
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-20-inference"
N = 400
SEED = 202612203


def check_e1(prev, base, cases):
    _, jobs = prior.load(prev)
    receipt = read(prior.STUDY / "receipts.json")
    if (
        receipt["contexts"] != read(prev / "config.json")["jobs"]
        or digest(prev / "schema.json") != digest(base / "schema.json")
        or read(prev / "config.json")["control"] != digest(base / "config.json")
    ):
        raise ValueError("Changed context")
    sig = sha256()
    ids = set()
    for i, a in prior.schedule():
        if a != "e1":
            continue
        p = prediction(prev, i, a)
        key = digest(p)
        rec = read(p)
        prior.verify_record(rec, i, a)
        ids.add(rec["response_id"])
        sig.update(key.encode())
        row = read(prev / f"scores/e1-{i}.json")
        if (
            row["ordinal"] != i
            or row["arm"] != a
            or row["prediction"] != key
            or jobs[a][i]["question"] != cases[i]["question"]
        ):
            raise ValueError("Changed E.1 alignment")
    if sig.hexdigest() != receipt["predictions"]["e1"] or len(ids) != N:
        raise ValueError("Changed E.1 generations")
    return jobs["e1"]


def protocol():
    files = [
        *prior.protocol()["modules"],
        "healthbench/linking/contrasts.py",
        "healthbench/inference.py",
        "research/inference.py",
        "research/inference_score.py",
        "research/discovery_score.py",
        "research/sihrd9_score.py",
    ]
    return dict(
        model=adapter.MODEL,
        seed=SEED,
        variants=list(VARIANTS),
        protocol=digest(STUDY / "protocol.md"),
        modules={s: digest(ROOT / s) for s in files},
    )


def prepare(out, base, source, db, prev):
    audit = (out / "audit.log").read_text()
    if (
        "Resultados conferidos com gold_v32.json." not in audit
        or "400 referências executadas." not in audit
    ):
        raise ValueError("Audit required")
    cases = adapter.inputs(source)
    adapter.verify(base, db)
    if digest(db) != (adapter.STUDY / "database.sha256").read_text().strip():
        raise ValueError("Database changed")
    control(base)
    base_jobs = check_e1(prev, base, cases)
    start = time.monotonic()
    with adapter.connect(db) as conn:
        blocks = contrasts(conn, adapter.TABLES)
    print("Contrast seconds", round(time.monotonic() - start, 2), flush=True)
    freeze(out / "schema.json", read(base / "schema.json"))
    hashes = {}
    for arm in VARIANTS:
        jobs = [
            dict(
                question=j["question"],
                evidence=j["evidence"] | blocks.get(arm, {}),
            )
            for j in base_jobs
        ]
        path = out / f"{arm}.json"
        freeze(path, jobs)
        hashes[arm] = digest(path)
    freeze(
        out / "config.json",
        dict(
            protocol=protocol(),
            jobs=hashes,
            control=digest(base / "config.json"),
            previous=digest(prev / "config.json"),
            ddl=digest(out / "schema.json"),
            audit=digest(out / "audit.log"),
        ),
    )
    print("Verified", len(base_jobs) * len(hashes), "jobs")


def load(out):
    cfg = read(out / "config.json")
    if (
        cfg["protocol"] != protocol()
        or cfg["ddl"] != digest(out / "schema.json")
        or cfg["audit"] != digest(out / "audit.log")
    ):
        raise ValueError("Protocol or inputs changed")
    data = {}
    for arm in VARIANTS:
        path = out / f"{arm}.json"
        if digest(path) != cfg["jobs"][arm]:
            raise ValueError("Changed evidence")
        data[arm] = read(path)
        if len(data[arm]) != N:
            raise ValueError("Incomplete jobs")
    return read(out / "schema.json")["ddl"], data


def schedule():
    rng = random.Random(SEED)
    for i in rng.sample(range(N), N):
        for arm in rng.sample(VARIANTS, len(VARIANTS)):
            yield i, arm


def generate(out, workers):
    ddl, data = load(out)
    for arm in VARIANTS:
        (out / "predictions" / arm).mkdir(exist_ok=True, parents=True)
    todo = []
    for i, arm in schedule():
        path = prediction(out, i, arm)
        if path.exists():
            verify_record(read(path), i, arm)
        else:
            todo.append((i, arm))
    if not todo:
        return
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    print("Pending", len(todo), flush=True)

    def run(item):
        i, arm = item
        r = predict(
            client, adapter.MODEL, ddl, **data[arm][i], variant=arm, dialect="DuckDB"
        )
        r.update(ordinal=i, arm=arm)
        save(prediction(out, i, arm), r)
        verify_record(r, i, arm)

    with OpenAI(api_key=key, timeout=120, max_retries=3) as client:
        run(todo[0])
        with ThreadPoolExecutor(workers) as pool:
            pending = [pool.submit(run, x) for x in todo[1:]]
            try:
                for n, f in enumerate(as_completed(pending), 2):
                    f.result()
                    if n % 50 == 0 or n == len(todo):
                        print(n, "of", len(todo), flush=True)
            except BaseException:
                for f in pending:
                    f.cancel()
                raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "generate", "score"])
    for key in ["out", "base", "source", "db", "prev"]:
        p.add_argument("--" + key, type=Path, required=key == "out")
    p.add_argument("--workers", type=int, default=20)
    p.add_argument("--follow", action="store_true")
    args = p.parse_args()
    out = private(args.out)
    if args.action != "generate" and not all((args.base, args.source, args.db)):
        p.error("Supply --base, --source and --db")
    with (out / f".{args.action}.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "prepare":
            if not args.prev:
                p.error("Supply --prev")
            prepare(out, args.base, args.source, args.db, args.prev)
        elif args.action == "generate":
            start = time.monotonic()
            try:
                generate(out, args.workers)
            except APIError as e:
                raise SystemExit(
                    f"Provider error {type(e).__name__}: {e.code}"
                ) from None
            finally:
                print("Elapsed", round(time.monotonic() - start, 2), flush=True)
        else:
            from .inference_score import score

            score(out, args.base, args.source, args.db, args.follow)


if __name__ == "__main__":
    main()
