"""Aggregate a sealed R1 per-database pilot without publishing prompts or SQL."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from pathlib import Path
import sqlite3

from healthbench.run import read
from . import ablation_plan as plan
from .ablation_runner import protocol, store
from .tracking import read as rows

STUDY = plan.BASE / "ablation/luna-pilot-r1"
SIZES = {k: d["n"] for k, d in read(plan.SPEC / "population.json").items()}


def weights():
    """One representative per physical database, weighted by its full case count."""
    result = {}
    for name, n in SIZES.items():
        if name not in {"bird", "spider"}:
            result[name, 0] = n
            continue
        cases = [
            r
            for r in rows(plan.BASE / "2026-12-19-c3/outcomes.csv")
            if r["dataset"] == name and r["variant"] == "a"
        ]
        counts = Counter(r["db"] for r in cases)
        for r in cases:
            if r["db"] in counts:
                result[name, int(r["ordinal"]) - 1] = counts.pop(r["db"])
    if len(result) != 35 or sum(result.values()) != sum(SIZES.values()):
        raise ValueError("Population drift")
    return result


def history():
    # Incremental calls only. H.3 omits the re-generated H.2 control.
    out = defaultdict(Counter)

    def add(name, arm, r, prefix="", scale=1):
        group = out[name, arm]
        group["calls"] += scale * bool(int(r[prefix + "input"]))
        for field in ("usd", "elapsed_s"):
            group[field] += float(r[prefix + field]) * scale

    for study in ("2026-12-19-c3", "2026-12-19-transfer"):
        for r in rows(plan.BASE / study / "outcomes.csv"):
            add(r["dataset"], r["variant"], r)
    for group in ["h1", "h2", "h3", "h456", "h78", *(f"h{i}" for i in range(9, 20))]:
        for r in rows(plan.BASE / ("2026-12-21-" + group) / "paired.csv"):
            name = r["dataset"]
            arm = r.get("arm", group)
            prefixes = {
                "h1": ["h1_"],
                "h3": ["review_"],
                "h9": ["plan_", "sql_"],
                "h16": ["", "review_"],
                "h17": ["", "review_"],
            }.get(arm, [""])
            for prefix in prefixes:
                add(name, arm, r, prefix, SIZES[name] / 100)
            if group == "h1" and name != "sihrd9":
                add(name, "f3", r, "base_", SIZES[name] / 100)
    return out


def aggregate(log):
    if (
        log.config["scope"] != "per-db"
        or log.config["model"] != "gpt-6-luna"
        or log.config["arms"] != list(plan.ARMS)
        or "reuse" in log.config
    ):
        raise ValueError("Expected a fresh full-matrix Luna pilot")
    w = weights()
    if set(w) != {
        (n, i) for n, indices in log.config["positions"].items() for i in indices
    }:
        raise ValueError("Unexpected selection")
    log.check_seal("generation")
    log.check_seal("scoring")
    usage = defaultdict(Counter)
    ids = set()
    for (key,) in log.db.execute(
        "SELECT key FROM events WHERE kind='call' ORDER BY key"
    ):
        record = log.get("call", key)
        if (
            record["usd"] is None
            or record["id"] in ids
            or record["model"] != log.config["model"]
        ):
            raise ValueError("Missing price, repeated response or changed model")
        ids.add(record["id"])
        if key.startswith("catalog/"):
            name = key.split("/")[1]
            arm = "catalog"
            weight = 1
        else:
            name, index, arm, _ = key.split("/")
            weight = w[name, int(index)]
        group = usage[name, arm]
        group["calls"] += 1
        group["full_calls"] += weight
        for field in ("usd", "elapsed_s"):
            group[field] += record[field]
            group["full_" + field] += weight * record[field]
        group["input"] += record["usage"]["prompt_tokens"]
        group["output"] += record["usage"]["completion_tokens"]
        detail = record["usage"]["prompt_tokens_details"]
        group["cached"] += detail["cached_tokens"]
        group["written"] += detail["cache_write_tokens"]
    if len(ids) != log.count("attempt"):
        raise ValueError("Unresolved or repeated attempts")
    for (name, i), weight in w.items():
        for arm in plan.ARMS:
            if not protocol.available(name, arm):
                continue
            key = protocol.case_key(name, i, arm)
            score = log.get("score", key)
            group = usage[name, arm]
            group["n"] += 1
            group["answerable"] += score["answerable"]
            group["hits"] += score["answerable"] and score["correct"]
            group["refusals"] += not score["answerable"] and score["correct"]
            group["invalid"] += score["status"] == "invalid"
            group["cm_sum"] += score["cm"] or 0
            group["full_score_s"] += score["elapsed_s"] * weight
    fields = "n answerable hits refusals invalid cm_sum calls input cached written output usd elapsed_s full_calls full_usd full_elapsed_s full_score_s".split()
    return [
        dict(dataset=n, arm=a, **{k: round(values[k], 9) for k in fields})
        for (n, a), values in sorted(usage.items())
    ]


def forecast(table):
    historical = history()
    totals = defaultdict(Counter)
    for r in table:
        name, arm = r["dataset"], r["arm"]
        group = totals[name]
        for k in ("n", "calls", "usd", "elapsed_s", "full_score_s"):
            group[k] += float(r[k])
        for k in ("calls", "usd", "elapsed_s"):
            projected = float(r["full_" + k])
            group["direct_" + k] += projected
            group["mixed_" + k] += historical.get((name, arm), {}).get(k, projected)
    return [
        dict(dataset=name, **{k: round(v, 8) for k, v in group.items()})
        for name, group in sorted(totals.items())
    ]


def write(path, items):
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(items[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path)
    args = parser.parse_args()
    path = STUDY / "usage.csv"
    if args.run:
        with closing(
            sqlite3.connect(
                (args.run / "journal.sqlite").resolve().as_uri() + "?mode=ro", uri=True
            )
        ) as db:
            data = aggregate(store.Journal(db, args.run))
        STUDY.mkdir(parents=True, exist_ok=True)
        write(path, data)
        write(STUDY / "forecast.csv", forecast(data))
    table = rows(path)
    projected = forecast(table)
    if plan.csv_text(projected) != (STUDY / "forecast.csv").read_text():
        raise ValueError("Forecast drift")
    print(
        {
            k: round(sum(r[k] for r in projected), 6)
            for k in projected[0]
            if k != "dataset"
        }
    )


if __name__ == "__main__":
    main()
