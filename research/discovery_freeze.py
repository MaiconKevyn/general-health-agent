"""Check receipts, export paired numeric outcomes and aggregate usage only."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
from statistics import median

from healthbench import grounding
from healthbench.prepare import digest
from healthbench.run import read, save
from . import discovery as study
from .discovery_tables import ARMS, LEVELS, STATUSES, metrics
from .sihrd9_score import bill
from .tables import csv_bytes


def usage(rows):
    result = []
    for level in (*LEVELS, "total"):
        for arm in ARMS:
            subset = [
                r
                for r in rows
                if r["arm"] == arm and (level == "total" or r["level"] == level)
            ]
            times = sorted(r["usage"]["elapsed_s"] for r in subset)
            totals = {
                k: sum(r["usage"][k] for r in subset)
                for k in ("input", "cached", "written", "long_write", "output")
            }
            result.append(
                dict(
                    level=level,
                    arm=arm,
                    n=len(subset),
                    **totals,
                    usd=f"{sum(Decimal(r['usage']['usd']) for r in subset):.9f}",
                    median_s=f"{median(times):.4f}",
                    p95_s=f"{times[len(times) * 95 // 100 - 1]:.4f}",
                    edited=sum(r["validation"]["status"] == "changed" for r in subset),
                    reused=sum(r.get("reused", False) for r in subset),
                )
            )
    return result


def export(out, base, source):
    _, jobs = study.load(out)
    cases = study.adapter.inputs(source)
    baseline = study.control(base)
    cfg = read(out / "config.json")
    if cfg["control"] != digest(base / "config.json"):
        raise ValueError("Changed control")
    receipts = read(out / "receipts.json")
    ids = set()
    hashes = {arm: sha256() for arm in study.VARIANTS}
    details = []
    paired = []
    counts = Counter()
    for i, arm in study.schedule():
        path = study.prediction(out, i, arm)
        pred = read(path)
        study.verify_record(pred, i, arm)
        key = digest(path)
        hashes[arm].update(key.encode())
        row = read(out / f"scores/{arm}-{i}.json")
        if (row["ordinal"], row["arm"], row["prediction"], row["usage"]) != (
            i,
            arm,
            key,
            bill(pred),
        ):
            raise ValueError("Receipt mismatch")
        ids.add(pred["response_id"])
        if pred["tier"] != "default":
            raise ValueError("Unexpected service tier")
        counts[row["outcome"]["status"]] += 1
    if len(ids) != 2000 or receipts != {
        "ids": 2000,
        "predictions": {a: h.hexdigest() for a, h in hashes.items()},
        "statuses": dict(counts),
    }:
        raise ValueError("Invalid batch")
    for i, c in enumerate(cases):
        level = c["difficulty"]
        lookup = jobs["e3"][i]["evidence"]["lookup_candidates_field_value_similarity"]
        pair = dict(pair=i + 1, level=level, candidates=len(lookup))
        if any(jobs[a][i]["question"] != c["question"] for a in study.VARIANTS):
            raise ValueError("Question mismatch")
        pieces = [jobs[a][i]["evidence"] for a in study.VARIANTS[:4]]
        if jobs["e5"][i]["evidence"] != {
            k: v for part in pieces for k, v in part.items()
        }:
            raise ValueError("Combined evidence mismatch")
        executed = []
        reused = []
        if baseline[i]["level"] != level:
            raise ValueError("Level mismatch")
        for arm in ARMS:
            if arm == "d1":
                pred = read(base / f"predictions/{i}.json")
                row = baseline[i]
                result = row["d1"]
                if pred["response_id"] in ids or row["usage"] != bill(pred):
                    raise ValueError("Invalid historical control")
                ids.add(pred["response_id"])
            else:
                row = read(out / f"scores/{arm}-{i}.json")
                result = row["outcome"]
                pred = read(study.prediction(out, i, arm))
                applied = grounding.apply(base / "catalog.sqlite", pred)
                sql = applied.get("sql")
                for name in ("status", "checks"):
                    if applied["grounding"][name] != row["validation"][name]:
                        raise ValueError("Spelling validation drift")
                if row["reused"]:
                    reused.append((sql, result))
                elif sql:
                    executed.append((sql, result))
            status = result["status"]
            pair[arm] = status if status in STATUSES else "failed"
            pair[arm + "_cm"] = f"{result['cm']:.12f}"
            details.append(
                dict(
                    level=level,
                    arm=arm,
                    usage=row["usage"],
                    validation=row["validation"],
                    reused=row.get("reused", False),
                )
            )
        if any(item not in executed for item in reused):
            raise ValueError("Unmatched reuse")
        paired.append(pair)
    report = out / "aggregates"
    report.mkdir(exist_ok=True)
    for name, rows in (
        ("paired", paired),
        ("metrics", metrics(paired)),
        ("usage", usage(details)),
    ):
        (report / f"{name}.csv").write_bytes(csv_bytes(rows))
    save(
        report / "receipts.json",
        dict(
            receipts,
            contexts=cfg["jobs"],
            protocol=cfg["protocol"],
            scoring=read(out / "scores/config.json"),
        ),
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "out", "base"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    print(export(study.private(args.out), args.base, args.source))
