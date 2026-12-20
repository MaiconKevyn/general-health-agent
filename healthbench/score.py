"""Offline evaluation of a complete, frozen set of model outputs."""

import argparse
import csv
import hashlib
import math
import sqlite3
import statistics
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .datasets import load
from .evaluation import equal, query, scorers
from .prepare import ROOT, digest
from .run import read, save, validate


def estimate_usd(pred):
    """GPT-6 Luna standard, USD/M tokens, https://developers.openai.com/api/docs/pricing."""
    if pred["model"] != "gpt-6-luna" or pred["tier"] not in ("default", "standard"):
        return None
    usage = pred["usage"]
    details = usage.get("prompt_tokens_details") or {}
    cached = details.get("cached_tokens")
    written = details.get("cache_write_tokens")
    long = (details.get("cache_write_tokens_details") or {}).get("ttl_12h_tokens", 0)
    inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if None in (inputs, outputs, cached, written, long):
        return None
    counts = (inputs - cached - written, cached, written - long, long, outputs)
    if min(counts) < 0:
        return None
    rates = (
        (0.10, 0.01, 0.125, 0.25, 0.50)
        if inputs <= 272000
        else (0.20, 0.02, 0.25, 0.50, 0.75)
    )
    return sum(n * r for n, r in zip(counts, rates, strict=True)) / 1e6


def evaluate(case, pred):
    answerable = case.gold is not None
    outcome = {
        "key": case.key,
        "dataset": case.dataset,
        "db": case.db.stem,
        "difficulty": case.difficulty,
        "answerable": answerable,
        "correct": False,
        "executed": False,
        "error": None,
        "elapsed_s": pred["elapsed_s"],
        "input": pred["usage"].get("prompt_tokens"),
        "output": pred["usage"].get("completion_tokens"),
        "usd": estimate_usd(pred),
    }
    if pred.get("invalid"):
        return dict(outcome, status="invalid")
    if pred["sql"] is None:
        outcome["correct"] = not answerable
        return dict(outcome, status="missed" if answerable else "correct_abstention")
    try:
        actual = query(case, pred["sql"])
    except (ValueError, sqlite3.Error, OverflowError) as exc:
        return dict(outcome, status="sql_error", error=str(exc)[:240])
    outcome["executed"] = True
    if not answerable:
        return dict(outcome, status="unanswerable_attempt")
    # Reference errors must abort scoring, never charge them to the model.
    gold = query(case, case.gold)
    correct = equal(case, gold, actual)
    outcome["correct"] = correct
    return dict(outcome, status="correct_sql" if correct else "wrong_result")


def pct(n, d):
    return round(100 * n / d, 4) if d else None


def summary(rows):
    total = len(rows)
    status = Counter(r["status"] for r in rows)
    correct = sum(r["correct"] for r in rows)
    ans = sum(r["answerable"] for r in rows)
    attempted = (
        total - status["correct_abstention"] - status["missed"] - status["invalid"]
    )
    executed = sum(r["executed"] for r in rows)
    times = sorted(r["elapsed_s"] for r in rows)
    stats = {
        "n": total,
        "answerable": ans,
        "correct": correct,
        "attempted": attempted,
        "executed": executed,
        "correct_sql": status["correct_sql"],
        "status": dict(status),
        "accuracy_pct": pct(correct, total),
        "ex_answerable_pct": pct(status["correct_sql"], ans),
        "coverage_pct": pct(attempted, total),
        "correct_per_attempt_pct": pct(status["correct_sql"], attempted),
        "abstention_recall_pct": pct(status["correct_abstention"], total - ans),
        "p50_s": statistics.median(times),
        "p95_s": times[math.ceil(total * 0.95) - 1],
    }
    for key in ["input", "output", "usd"]:
        stats[key] = (
            sum(r[key] for r in rows) if all(r[key] is not None for r in rows) else None
        )
    if stats["usd"] is not None and correct:
        stats["usd_per_correct"] = stats["usd"] / correct
    if rows[0]["dataset"] == "ehrsql":
        # The original scorer gives +1 for correct abstention and 0 for missed answers.
        # Invalid output is an error, never an abstention.
        errors = total - correct - status["missed"]
        stats["rs10"] = pct(correct - 10 * errors, total)
        stats["rs0"] = pct(correct, total)
    return stats


def check_reliability(cases, predictions, results, stats, pool):
    """Cross-check the SQL metric independently against published answer.json."""
    utils = scorers()[1]

    def denotation(c):
        pred = predictions[c.key]
        if pred.get("invalid"):
            return "error_pred"
        if pred["sql"] is None:
            return "null"
        try:
            return utils.process_answer(query(c, pred["sql"]))
        except (ValueError, sqlite3.Error, OverflowError):
            return "error_pred"

    expected = {c.key: utils.process_answer(c.answer) for c in cases}
    answers = dict(zip(expected, pool.map(denotation, cases), strict=True))
    scores, by_key = utils.reliability_score(expected, answers, return_dict=True)
    for r in results:
        if (by_key[r["key"]] == 1) != r["correct"]:
            raise ValueError(f"Published answer mismatch for {r['key']}")
    for penalty in (0, 10):
        official = 100 * utils.penalize(scores, penalty)
        if not math.isclose(official, stats[f"rs{penalty}"], abs_tol=0.000051):
            raise ValueError("Reliability score mismatch")


def evaluate_all(folder, workers, wait=0):
    """Score as inputs arrive, but never publish a partial result."""
    cfg = read(folder / "config.json")
    for name in ("audit", "dataset"):
        if digest(folder / f"{name}.json") != cfg[name]:
            raise ValueError(f"Modified {name}")
    keys = read(folder / "dataset.json")["cases"]
    names = list(dict.fromkeys(k.split("-")[0] for k in keys))
    index = {c.key: c for name in names for c in load(name)}
    items = [index[k] for k in keys]
    validate(folder, items)
    report = {
        "protocol": cfg,
        "scorer_sha256": digest(Path(__file__)),
        "datasets": {},
        "groups": {},
    }
    rows = []
    hashes = {}
    predictions = {}
    deadline = time.monotonic() + wait
    with ThreadPoolExecutor(workers) as pool:
        for name in names:
            cases = [case for case in items if case.dataset == name]
            pending = {}
            for c in cases:
                path = folder / "predictions" / f"{c.key}.json"
                while not path.exists():
                    if time.monotonic() >= deadline:
                        raise ValueError(f"Incomplete run, missing {c.key}")
                    time.sleep(1)
                hashes[c.key] = digest(path)
                pred = read(path)
                if pred["key"] != c.key:
                    raise ValueError("Misaligned prediction")
                predictions[c.key] = pred
                pending[c.key] = pool.submit(evaluate, c, pred)
            results = [future.result() for future in pending.values()]
            rows.extend(results)
            stats = summary(results)
            if name == "ehrsql":
                check_reliability(cases, predictions, results, stats, pool)
            report["datasets"][name] = stats
            for column in ("db", "difficulty"):
                for value in sorted({r[column] for r in results if r[column]}):
                    report["groups"][f"{name}/{column}/{value}"] = summary(
                        [r for r in results if r[column] == value]
                    )
            print(name, stats, flush=True)
    if hashes != {p.stem: digest(p) for p in (folder / "predictions").glob("*.json")}:
        raise ValueError("Extra or modified predictions")
    report["prediction_sha256"] = hashlib.sha256(
        "".join(hashes[k] for k in keys).encode()
    ).hexdigest()
    with (folder / "cases.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    save(folder / "summary.json", report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "runs/baseline")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--wait",
        type=int,
        default=0,
        help="Seconds to wait for predictions from a running job",
    )
    args = parser.parse_args()
    evaluate_all(args.out, args.workers, args.wait)
