"""Rebuild the paired comparison without the SIHRD9 database or Ollama."""

import csv
import json
import statistics
from collections import Counter
from pathlib import Path

from .discovery_tables import mcnemar
from .qwen_tables import ACCEPTED, LEVELS
from .tables import csv_bytes

STUDY = Path(__file__).resolve().parents[1] / "experiments/2026-12-20-qwen400"
ARMS = ("zero", "c3", "d1")
TIMING = ("elapsed_s", "decode_s", "input", "output", "finish")
GROUNDING = {"skipped", "unchanged", "changed", "fallback", "budget"}


def validate(rows):
    pairs = {(int(r["position"]), r["arm"]): r for r in rows}
    if len(rows) != 1200 or set(pairs) != {(i, a) for i in range(400) for a in ARMS}:
        raise ValueError("Expected 400 complete triples")
    if Counter(r["level"] for r in rows if r["arm"] == "zero") != dict.fromkeys(
        LEVELS, 100
    ):
        raise ValueError("Unexpected difficulty counts")
    for (i, arm), r in pairs.items():
        if r["level"] != pairs[i, "zero"]["level"] or not 0 <= float(r["cm"]) <= 1:
            raise ValueError("Level or CM mismatch")
        if not r["status"] or not r["status"].isascii() or not r["status"].isalpha():
            raise ValueError("Invalid status")
        if arm == "d1":
            if r["grounding"] not in GROUNDING or any(r[k] != "" for k in TIMING):
                raise ValueError("Bad D.1 validation or duplicate inference")
            if r["grounding"] != "changed" and any(
                r[k] != pairs[i, "c3"][k] for k in ("status", "cm")
            ):
                raise ValueError("Changed outcome without SQL edit")
        elif (
            r["grounding"]
            or not r["finish"]
            or any(float(r[k]) < 0 for k in TIMING[:-1])
        ):
            raise ValueError("Invalid inference data")
        if str(r["fence"]) not in ({"0", "1"} if arm == "zero" else {""}):
            raise ValueError("Unexpected fence flag")


def summarize(rows):
    validate(rows)
    metrics = []
    for level in ("total", *LEVELS):
        group = [r for r in rows if level == "total" or r["level"] == level]
        hits = {
            arm: {
                r["position"]
                for r in group
                if r["arm"] == arm and r["status"] in ACCEPTED
            }
            for arm in ARMS
        }
        for arm in ARMS:
            items = [r for r in group if r["arm"] == arm]
            n = len(items)
            counts = Counter(r["status"] for r in items)
            ref, ok = hits["zero"], hits[arm]
            gains, losses = len(ok - ref), len(ref - ok)
            executed = len(ok) + counts["mismatch"]
            metrics.append(
                dict(
                    level=level,
                    arm=arm,
                    n=n,
                    accepted=len(ok),
                    accepted_pct=f"{100 * len(ok) / n:.2f}",
                    exact=counts["exato"],
                    superset=counts["superset"],
                    series=counts["series"],
                    executed=executed,
                    mismatch=counts["mismatch"],
                    abstained=counts["abstained"],
                    failed=n - executed - counts["abstained"],
                    timeout=counts["timeout"],
                    invalid=counts["invalid"],
                    cm_pct=f"{100 * statistics.fmean(float(r['cm']) for r in items):.6f}",
                    both=len(ref & ok),
                    only_agent=gains,
                    only_zero=losses,
                    neither=n - len(ref | ok),
                    delta_pp=f"{100 * (gains - losses) / n:.2f}",
                    p_exact=f"{mcnemar(gains, losses):.9g}"
                    if arm == "d1" and level == "total"
                    else "",
                    changed=sum(r["grounding"] == "changed" for r in items),
                    gains_vs_c3=len(ok - hits["c3"]) if arm == "d1" else "",
                    losses_vs_c3=len(hits["c3"] - ok) if arm == "d1" else "",
                )
            )
    return metrics


def performance(rows):
    results = []
    for arm in ("zero", "c3", "total"):
        items = [r for r in rows if r["arm"] != "d1" and arm in (r["arm"], "total")]
        times = [float(r["elapsed_s"]) for r in items]
        tokens = sum(int(r["output"]) for r in items)
        decode = sum(float(r["decode_s"]) for r in items)
        results.append(
            dict(
                arm=arm,
                calls=len(items),
                input_tokens=sum(int(r["input"]) for r in items),
                output_tokens=tokens,
                elapsed_s=f"{sum(times):.3f}",
                median_s=f"{statistics.median(times):.3f}",
                decode_tokens_s=f"{tokens / decode:.2f}" if decode else "",
                normal_stops=sum(r["finish"] == "stop" for r in items),
            )
        )
    return results


def publish(out):
    rows = []
    for i in range(400):
        block = json.loads((out / "scores" / f"{i}.json").read_text())
        if [r["position"] for r in block] != [i] * 3:
            raise ValueError("Mismatched checkpoint")
        rows.extend(block)
    metrics = summarize(rows)
    for name, table in [
        ("outcomes", rows),
        ("metrics", metrics),
        ("performance", performance(rows)),
    ]:
        (out / f"{name}.csv").write_bytes(csv_bytes(table))
    verify(out)


def verify(directory=STUDY):
    with (directory / "outcomes.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    metrics = summarize(rows)
    for name, table in [("metrics", metrics), ("performance", performance(rows))]:
        if csv_bytes(table) != (directory / f"{name}.csv").read_bytes():
            raise ValueError(f"Changed {name}")
    for r in metrics[:3]:
        print(
            r["arm"],
            r["accepted"],
            r["executed"],
            r["cm_pct"],
            r["only_agent"],
            r["only_zero"],
            r["p_exact"],
        )
    return metrics


if __name__ == "__main__":
    verify()
