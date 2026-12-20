"""Post hoc RQ3 intervals conditional on frozen predictions and interventions."""

import argparse
from collections import defaultdict
import random
from statistics import quantiles

from .robust_tables import STUDY as ROBUST, VALID, group_cases
from .tables import ROOT, csv_bytes, sha
from .variability_tables import HIT, STUDY as RUNS, groups

STUDY = ROOT / "experiments/2026-12-20-rq3"
DRAWS = 10_000
SEED = 20261222
METRICS = ("repeated_pct", "later_pct", "later_minus_repeated_pp", "missed_pct")


def families():
    """Return one block (nR, dR, nL, dL) per eligible schema-local family."""
    for line in (STUDY / "inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError(f"Changed input: {name}")
    cases, pairs = group_cases((ROBUST / "pairs.csv").read_bytes())
    keys = {(r["dataset"], r["ordinal"]): k for k, r in cases.items()}
    if len(keys) != len(cases):
        raise ValueError("Duplicate R1 question")
    result = {}
    for db, questions in groups((RUNS / "outcomes.csv").read_bytes()):
        blocks = defaultdict(lambda: [0, 0, 0, 0])
        for first, second, third in questions:
            if first["d1"] != HIT:
                continue
            key = keys.pop((db, first["ordinal"]))
            if not cases[key]["eligible"]:
                continue
            scenarios = pairs[key]
            if any(row["state"] not in VALID for row in scenarios.values()):
                raise ValueError("Incomplete eligible pair")
            strict = any(
                scenario != "upper"
                and row["state"] == "different"
                and row["detail"] not in {"empty_null", "numeric_close"}
                for scenario, row in scenarios.items()
            )
            block = blocks[int(first["family"])]
            offset = 0 if second["d1"] == third["d1"] == HIT else 2
            block[offset] += 1
            block[offset + 1] += strict
        result[db] = [blocks[i] for i in sorted(blocks)]
    if keys:
        raise ValueError("Unmatched R1 questions")
    return result


def totals(blocks):
    return tuple(map(sum, zip(*blocks, strict=True)))


def estimates(counts):
    nr, dr, nl, dl = counts
    repeated, later = 100 * dr / nr, 100 * dl / nl
    return repeated, later, later - repeated, 100 * dr / (dr + dl)


def draw(strata, rng):
    """Draw each family jointly for both groups and restore schema sizes."""
    pooled = [0.0] * 4
    for size, blocks in strata:
        sample = totals(rng.choices(blocks, k=len(blocks)))
        weight = size / (sample[0] + sample[2])
        for i, value in enumerate(sample):
            pooled[i] += weight * value
    return estimates(pooled)


def tables():
    counts, strata = [], []
    for db, blocks in families().items():
        nr, dr, nl, dl = totals(blocks)
        strata.append((nr + nl, blocks))
        counts.append(
            dict(
                dataset=db,
                families=len(blocks),
                repeated=nr,
                strict_repeated=dr,
                later=nl,
                strict_later=dl,
                missed_pct=f"{100 * dr / (dr + dl):.4f}",
            )
        )
    point = estimates(totals(totals(blocks) for _, blocks in strata))
    rng = random.Random(SEED)
    samples = [draw(strata, rng) for _ in range(DRAWS)]
    intervals = []
    for metric, estimate, values in zip(
        METRICS, point, zip(*samples, strict=True), strict=True
    ):
        cuts = quantiles(values, n=40, method="inclusive")
        intervals.append(
            dict(
                metric=metric,
                estimate=f"{estimate:.4f}",
                low=f"{cuts[0]:.4f}",
                high=f"{cuts[-1]:.4f}",
            )
        )
    return {"counts.csv": csv_bytes(counts), "intervals.csv": csv_bytes(intervals)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create new tables once")
    write = parser.parse_args().write
    for name, data in tables().items():
        path = STUDY / name
        if write:
            with path.open("xb") as stream:
                stream.write(data)
        if path.read_bytes() != data:
            raise ValueError(f"RQ3 mismatch: {name}")
        print(data.decode(), end="")


if __name__ == "__main__":
    main()
