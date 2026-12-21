"""Prepare frozen contexts and collect independent, resumable F-arm generations."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import fcntl
import os
from pathlib import Path
import random
import time

from dotenv import dotenv_values
from openai import APIError, OpenAI

from healthbench.inference import predict
from healthbench.linking import semantics as engine
from healthbench.linking.semantics import VARIANTS
from healthbench.linking.documentation import Dictionary
from . import inference as prior
from .inference_freeze import verify_batch
from . import inference_tables
from .discovery import control, prediction, verify_record
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from . import sihrd9 as adapter
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-semantics"
N = 400
SEED = 202612216


DOCUMENT = "f67c740f3384606c98f15e2965af68682f8218e3387e644642eb9a76ca9ec662"


def controls(first, base, prev, source):
    receipt, cases = verify_batch(first, base, prev, source)
    if receipt != read(prior.STUDY / "receipts.json"):
        raise ValueError("Historical receipt drift")
    old = inference_tables.rows(prior.STUDY / "paired.csv")
    inference_tables.validate(old)
    baseline = control(base)
    for i, r in enumerate(old):
        for a in inference_tables.ARMS:
            if a == "d1":
                result = baseline[i]["d1"]
            else:
                folder = prev if a == "e1" else first
                row = read(folder / f"scores/{a}-{i}.json")
                if (
                    row["prediction"] != digest(prediction(folder, i, a))
                    or row["ordinal"] != i
                    or row["arm"] != a
                ):
                    raise ValueError("Changed historical prediction")
                result = row["outcome"]
            status = result["status"]
            if (status if status in inference_tables.STATUSES else "failed") != r[
                a
            ] or f"{result['cm']:.12f}" != r[a + "_cm"]:
                raise ValueError("Historical score drift")
    return read(first / "f3.json"), cases


def protocol():
    files = [
        *prior.protocol()["modules"],
        "healthbench/linking/semantics.py",
        "healthbench/linking/documentation.py",
        "research/semantics.py",
        "research/semantics_score.py",
        "research/inference_freeze.py",
        "research/inference_tables.py",
    ]
    return dict(
        model=adapter.MODEL,
        seed=SEED,
        variants=list(VARIANTS),
        protocol=digest(STUDY / "protocol.md"),
        modules={s: digest(ROOT / s) for s in files},
        document=DOCUMENT,
    )


def prepare(out, base, source, db, prev, first):
    import yaml

    if digest(out / "audit.log") != read(first / "config.json")["audit"]:
        raise ValueError("Revalidate all references")
    adapter.verify(base, db)
    if digest(db) != (adapter.STUDY / "database.sha256").read_text().strip():
        raise ValueError("Database changed")
    jobs, cases = controls(first, base, prev, source)
    path = source / "knowledge/sihrd9.yaml"
    if digest(path) != DOCUMENT:
        raise ValueError("Dictionary changed")
    doc = yaml.safe_load(path.read_text())
    with adapter.connect(db) as conn:
        blocks = engine.inspect(conn, adapter.TABLES, adapter.LOOKUPS)
        docs = Dictionary(conn, adapter.TABLES, doc)
    definitions = " ".join(docs.entries.values()).casefold()
    if any(c["question"].casefold() in definitions for c in cases):
        raise ValueError("Question in dictionary")
    freeze(out / "schema.json", read(base / "schema.json"))
    hashes = {}
    for arm in VARIANTS:
        jobs_out = [
            dict(
                question=j["question"],
                evidence=engine.evidence(
                    arm, j["question"], j["evidence"], blocks, docs
                ),
            )
            for j in jobs
        ]
        path = out / f"{arm}.json"
        freeze(path, jobs_out)
        hashes[arm] = digest(path)
    freeze(
        out / "config.json",
        dict(
            protocol=protocol(),
            jobs=hashes,
            control=digest(base / "config.json"),
            previous=digest(prev / "config.json"),
            first=digest(first / "config.json"),
            ddl=digest(out / "schema.json"),
            audit=digest(out / "audit.log"),
        ),
    )
    print(len(jobs) * len(hashes), "jobs", len(docs.entries), "definitions")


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
            client, adapter.MODEL, ddl, **data[arm][i], variant="f3", dialect="DuckDB"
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
    for key in ["out", "base", "source", "db", "prev", "first"]:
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
            if not args.prev or not args.first:
                p.error("Supply --prev and --first")
            prepare(out, args.base, args.source, args.db, args.prev, args.first)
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
            from .semantics_score import score

            score(out, args.base, args.source, args.db, args.follow)


if __name__ == "__main__":
    main()
