"""Rebuild the Qwen pilot comparison from numerical outcomes. No database or model."""

import csv
import statistics
from collections import Counter
from .tables import ROOT, csv_bytes

STUDY = ROOT / "experiments/2026-12-20-qwen14"
LEVELS = ("facil", "media", "dificil", "muito_dificil")
ARMS = ("zero", "json", "a", "c3", "d1")
ACCEPTED = {"exato", "superset", "series"}


def summarize(rows):
    pairs = {(int(r["position"]), r["arm"]): r for r in rows}
    expected = {(i, arm) for i in range(20) for arm in ARMS}
    if len(rows) != len(expected) or set(pairs) != expected:
        raise ValueError("Expected 20 complete pairs for every variant")
    for (i, arm), r in pairs.items():
        if r["level"] != LEVELS[i % 4] or not 0 <= float(r["cm"]) <= 1:
            raise ValueError("Unexpected level or CM")
        if arm == "d1":
            if any(r[k] != "" for k in ("input", "output", "decode_s", "elapsed_s")):
                raise ValueError("Duplicate inference cost")
            c3 = pairs[i, "c3"]
            if r["grounding"] != "changed" and any(
                r[k] != c3[k] for k in ("status", "cm")
            ):
                raise ValueError("Unchanged SQL must reuse its result")
    table = []
    for level in ("total", *LEVELS):
        indices = [i for i in range(20) if level == "total" or LEVELS[i % 4] == level]
        for arm in ARMS:
            entries = [pairs[i, arm] for i in indices]
            counts = Counter(r["status"] for r in entries)
            ok = {i for i in indices if pairs[i, arm]["status"] in ACCEPTED}
            reference = {i for i in indices if pairs[i, "zero"]["status"] in ACCEPTED}
            executed = len(ok) + counts["mismatch"]
            n = len(indices)
            table.append(
                dict(
                    level=level,
                    arm=arm,
                    n=n,
                    accepted=len(ok),
                    exact=counts["exato"],
                    executed=executed,
                    abstained=counts["abstained"],
                    failed=n - executed - counts["abstained"],
                    cm_pct=f"{100 * statistics.fmean(float(r['cm']) for r in entries):.4f}",
                    gains_vs_zero=len(ok - reference),
                    losses_vs_zero=len(reference - ok),
                    changed=sum(r["grounding"] == "changed" for r in entries),
                )
            )
    return table


def performance(rows):
    results = []
    for arm in (*ARMS[:-1], "total"):
        group = [r for r in rows if r["arm"] != "d1" and arm in (r["arm"], "total")]
        elapsed = [float(r["elapsed_s"]) for r in group]
        decode = sum(float(r["decode_s"]) for r in group)
        tokens = sum(int(r["output"]) for r in group)
        results.append(
            dict(
                arm=arm,
                calls=len(group),
                input_tokens=sum(int(r["input"]) for r in group),
                output_tokens=tokens,
                elapsed_s=f"{sum(elapsed):.3f}",
                median_s=f"{statistics.median(elapsed):.3f}",
                decode_tokens_s=f"{tokens / decode:.2f}" if decode else "",
            )
        )
    return results


def main():
    with (STUDY / "outcomes.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    for name, fn in [("metrics", summarize), ("performance", performance)]:
        if csv_bytes(fn(rows)) != (STUDY / f"{name}.csv").read_bytes():
            raise ValueError(f"Changed {name}")
    print("Verified 20 questions, 80 generations and 100 outcomes.")
    for r in summarize(rows)[:5]:
        print(r["arm"], r["accepted"], r["cm_pct"])


if __name__ == "__main__":
    main()
