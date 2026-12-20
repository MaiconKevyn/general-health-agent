"""Offline D.1 and NOCASE on the same private C.3 outputs. No model calls."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import os
from pathlib import Path
import sqlite3
import time

from healthbench.database import execute
from healthbench.grounding import apply
from healthbench.prepare import digest
from healthbench.run import read, save, freeze
from healthbench.score import evaluate
from .d1_control import nocase
from .external_d1 import normalized
from .mini_generate import setup, usage, private
from .transfer import load, validated, scorer, answer_hash, SIZES
from .transfer_score import gold_index


def external_status(case, sql, ref, process):
    # Same scoring as transfer_score.score after normalization. That function
    # enforces a Luna model ID, so check Mini provenance separately via usage().
    if sql is None:
        return "missed" if ref else "correct_abstention"
    try:
        rows = execute(case.db, sql, 60)
    except (ValueError, sqlite3.Error, OverflowError):
        return "sql_error"
    if ref is None:
        return "unanswerable_attempt"
    return "correct_sql" if answer_hash(process(rows)) == ref[0] else "wrong_result"


def compare(case, pred, record, ref, post, process):
    cache = {}
    result = {"fallback": 0, "case_c3": "", "case_d1": "", "case_nocase": ""}
    checks = record["grounding"]["checks"]
    for variant, sql in (
        ("c3", pred.get("sql")),
        ("d1", record.get("sql")),
        ("nocase", pred.get("sql")),
    ):
        if case.dataset in SIZES:
            main, alt, skip = normalized(sql, checks, post, variant == "nocase")
            result["fallback"] |= int(skip)
            for name, effective in ((variant, main), ("case_" + variant, alt)):
                if effective not in cache:
                    cache[effective] = (
                        "invalid"
                        if pred.get("invalid")
                        else external_status(case, effective, ref, process)
                    )
                result[name] = cache[effective]
        else:
            if variant == "nocase" and checks:
                sql = nocase(sql, checks)
            if sql not in cache:
                cache[sql] = evaluate(case, dict(pred, sql=sql))["status"]
            result[variant] = cache[sql]
    return result


def run(out, workers, follow):
    items = setup(out)
    ext, _ = load()
    post, process = scorer()
    target = out / "scores"
    target.mkdir(exist_ok=True)
    freeze(
        out / "scoring.json",
        dict(
            script=digest(Path(__file__)),
            config=digest(out / "config.json"),
            workers=workers,
        ),
    )
    with ThreadPoolExecutor(workers) as pool:
        refs = gold_index(ext, validated(ext), post, process, pool)
        print("Verified external answers", len(refs), flush=True)

        def score(c):
            name = c.key + ".json"
            path = out / "predictions" / name
            dest = target / name
            source = digest(path)
            if dest.exists():
                if read(dest)["source"] != source:
                    raise ValueError("Checkpoint changed")
                return
            p = read(path)
            usage(p)
            if p["key"] != c.key or "grounding" in p or "plan" in p:
                raise ValueError(c.key)
            record = apply(c.db, p)
            statuses = compare(c, p, record, refs.get(c.key), post, process)
            save(dest, dict(record, source=source, statuses=statuses))

        deadline = time.monotonic() + follow
        while items:
            files = {p.stem for p in (out / "predictions").glob("*.json")}
            ready = [c for c in items if c.key in files]
            if ready:
                list(pool.map(score, ready))
                items = [c for c in items if c.key not in files]
                print("Scored", 6275 - len(items), flush=True)
            elif time.monotonic() >= deadline:
                raise RuntimeError(f"Awaiting {len(items)} predictions")
            else:
                time.sleep(3)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8, choices=range(1, 9))
    ap.add_argument("--follow", type=int, default=0)
    args = ap.parse_args()
    os.umask(0o077)
    out = private(args.out)
    with (out / ".score.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(out, args.workers, args.follow)
