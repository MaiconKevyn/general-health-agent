"""Reconstruct paired comparisons from non-textual outcomes, without a database or SDK."""

import csv
from collections import Counter
from math import comb, fsum
from pathlib import Path

from .tables import csv_bytes

STUDY = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-20-discovery"
ARMS = ("d1", "e1", "e2", "e3", "e4", "e5")
LEVELS = ("facil", "media", "dificil", "muito_dificil")
OK = {"exato", "superset", "series"}
STATUSES = OK | {"mismatch", "timeout", "failed", "abstained"}


def mcnemar(gains, losses):
    n = gains + losses
    return min(
        1.0, 2 * sum(comb(n, k) for k in range(min(gains, losses) + 1)) / (1 << n)
    )


def holm(pvalues):
    running = 0
    adjusted = {}
    for i, k in enumerate(sorted(pvalues, key=pvalues.get)):
        running = max(running, (len(pvalues) - i) * pvalues[k])
        adjusted[k] = min(1.0, running)
    return adjusted


def validate(rows):
    if len(rows) != 400 or [int(r["pair"]) for r in rows] != list(range(1, 401)):
        raise ValueError("Invalid pairing")
    if Counter(r["level"] for r in rows) != dict.fromkeys(LEVELS, 100):
        raise ValueError("Invalid cohort")
    for row in rows:
        for k in ARMS:
            if row[k] not in STATUSES or not 0 <= float(row[k + "_cm"]) <= 1:
                raise ValueError("Bad outcome")
            if row[k] == "abstained" and float(row[k + "_cm"]) != 0:
                raise ValueError("CM on abstention")


def metrics(rows):
    validate(rows)
    result = []
    for level in (*LEVELS, "total"):
        block = [r for r in rows if level == "total" or r["level"] == level]
        tests = {}
        for arm in ARMS:
            freq = Counter(r[arm] for r in block)
            accepted = sum(freq[k] for k in OK)
            gains = sum(r[arm] in OK and r["d1"] not in OK for r in block)
            losses = sum(r[arm] not in OK and r["d1"] in OK for r in block)
            exact_gains = sum(r[arm] == "exato" and r["d1"] != "exato" for r in block)
            exact_losses = sum(r[arm] != "exato" and r["d1"] == "exato" for r in block)
            n = len(block)
            result.append(
                dict(
                    level=level,
                    arm=arm,
                    n=n,
                    accepted=accepted,
                    accepted_pct=f"{100 * accepted / n:.2f}",
                    exact=freq["exato"],
                    superset=freq["superset"],
                    series=freq["series"],
                    executed=accepted + freq["mismatch"],
                    mismatch=freq["mismatch"],
                    abstained=freq["abstained"],
                    timeout=freq["timeout"],
                    other_failure=freq["failed"],
                    cm_pct=f"{100 * fsum(float(r[arm + '_cm']) for r in block) / n:.6f}",
                    gains=gains,
                    losses=losses,
                    ties=n - gains - losses,
                    delta_pp=f"{100 * (gains - losses) / n:.2f}",
                    exact_gains=exact_gains,
                    exact_losses=exact_losses,
                    p="",
                    p_holm="",
                )
            )
            if level == "total" and arm != "d1":
                tests[arm] = mcnemar(gains, losses)
    adjusted = holm(tests)
    for r in result:
        if r["level"] == "total" and r["arm"] in tests:
            r["p"] = f"{tests[r['arm']]:.8g}"
            r["p_holm"] = f"{adjusted[r['arm']]:.8g}"
    return result


def verify(directory=STUDY):
    with (directory / "paired.csv").open() as f:
        pairs = list(csv.DictReader(f))
    values = metrics(pairs)
    if csv_bytes(values) != (directory / "metrics.csv").read_bytes():
        raise ValueError("Published metrics differ")
    with (directory.parent / "2026-12-20-sihrd9" / "series.csv").open() as f:
        d1 = {r["level"]: r for r in csv.DictReader(f) if r["variant"] == "d1"}
    for r in values:
        if r["arm"] == "d1":
            old = d1[r["level"]]
            for field in (
                "n",
                "accepted",
                "exact",
                "superset",
                "series",
                "executed",
                "abstained",
                "cm_pct",
            ):
                if str(r[field]) != old[field]:
                    raise ValueError(f"Baseline drift: {field}")
        if r["level"] == "total":
            print(
                r["arm"],
                r["accepted"],
                r["gains"],
                r["losses"],
                r["delta_pp"],
                r["p_holm"],
            )
    if any(not 0 <= int(row["candidates"]) <= 12 for row in pairs):
        raise ValueError("Bad lookup count")
    for found in (True, False):
        sub = [r for r in pairs if bool(int(r["candidates"])) == found]
        accepted = {a: sum(r[a] in OK for r in sub) for a in ("d1", "e3", "e5")}
        print("Lookup hits" if found else "No hits", len(sub), accepted)
    print("All accepted", sum(all(r[a] in OK for a in ARMS) for r in pairs))
    print("None accepted", sum(all(r[a] not in OK for a in ARMS) for r in pairs))
    return values


if __name__ == "__main__":
    verify()
