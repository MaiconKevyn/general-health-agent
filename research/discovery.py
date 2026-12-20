"""Prepare frozen contexts and collect independent, resumable E-arm generations."""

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

from healthbench import combined
from healthbench.agent import SYSTEM
from healthbench.linking.discovery import Discovery, VARIANTS
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from . import sihrd9 as adapter
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-20-discovery"
N = 400
SEED = 20261220


def control(base):
    expected = read(adapter.STUDY / "summary.json")["predictions_sha256"]
    if read(base / "summary.json")["predictions_sha256"] != expected:
        raise ValueError("Unexpected control")
    sig = sha256()
    rows = []
    for i in range(N):
        path = base / "predictions" / f"{i}.json"
        key = digest(path)
        pred = read(path)
        row = read(base / "scores" / f"{i}.json")
        if (
            pred["ordinal"] != i
            or row["prediction"] != key
            or pred["model"] != adapter.MODEL
        ):
            raise ValueError("Invalid control alignment")
        sig.update(key.encode())
        extra = base / "series" / f"{i}-c3.json"
        if extra.exists():
            if row["changed"] or row["d1"]["status"] != "ValueError":
                raise ValueError("Invalid series checkpoint")
            row["d1"] = row["c3"] = read(extra)
        rows.append(row)
    if sig.hexdigest() != expected:
        raise ValueError("Control predictions changed")
    from .sihrd9_score import measures
    from .tables import csv_bytes

    if csv_bytes(measures(rows)) != (adapter.STUDY / "series.csv").read_bytes():
        raise ValueError("Control scores changed")
    return rows


def protocol():
    files = [
        "healthbench/" + s + ".py"
        for s in (
            "agent",
            "combined",
            "projection",
            "ranking",
            "output",
            "sql_only",
            "grounding",
            "linking/profiler",
            "linking/linker",
            "linking/discovery",
        )
    ]
    files += ["research/sihrd9.py", "research/discovery.py"]
    return dict(
        model=adapter.MODEL,
        seed=SEED,
        variants=list(VARIANTS),
        protocol=digest(STUDY / "protocol.md"),
        modules={s: digest(ROOT / s) for s in files},
    )


def prepare(out, base, source, db):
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
    origin = read(base / "config.json")
    if (
        origin["prompt"]
        != sha256(
            (SYSTEM + combined.INSTRUCTIONS).replace("SQLite", "DuckDB").encode()
        ).hexdigest()
    ):
        raise ValueError("Changed prompt")
    base_jobs = read(base / "jobs.json")
    for job, c in zip(base_jobs, cases, strict=True):
        if set(job) != {"question", "evidence"} or job["question"] != c["question"]:
            raise ValueError("Changed control job")
    start = time.monotonic()
    with adapter.connect(db) as conn:
        model = Discovery.inspect(conn, adapter.TABLES, adapter.LOOKUPS)
    print("Discovery seconds", round(time.monotonic() - start, 2), flush=True)
    freeze(out / "schema.json", read(base / "schema.json"))
    hashes = {}
    for arm in VARIANTS:
        jobs = [
            dict(
                question=j["question"],
                evidence=model.evidence(arm, j["question"], j["evidence"]),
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


def prediction(out, i, arm):
    return out / "predictions" / arm / f"{i}.json"


def verify_record(rec, i, arm):
    if (rec["ordinal"], rec["arm"], rec["model"]) != (i, arm, adapter.MODEL) or not rec[
        "response_id"
    ]:
        raise ValueError("Prediction mismatch")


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
        r = combined.predict(client, adapter.MODEL, ddl, **data[arm][i])
        r.update(ordinal=i, arm=arm)
        save(prediction(out, i, arm), r)
        verify_record(r, i, arm)

    with OpenAI(api_key=key, timeout=120, max_retries=3) as raw:
        client = adapter.dialect_client(raw)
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
    for key in ["out", "base", "source", "db"]:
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
            prepare(out, args.base, args.source, args.db)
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
            from .discovery_score import score

            score(out, args.base, args.source, args.db, args.follow)


if __name__ == "__main__":
    main()
