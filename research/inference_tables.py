"""Offline results. No database, credentials, inference code or third-party imports."""

from collections import Counter
import csv
from decimal import Decimal
from math import fsum
from pathlib import Path

from . import discovery_tables as prior
from .discovery_tables import LEVELS, OK, STATUSES, holm, mcnemar
from .tables import csv_bytes

STUDY = Path(__file__).resolve().parents[1] / "experiments" / "2026-12-20-inference"
CONTROLS = ("d1", "e1")
NEW = ("f1", "f2", "f3")
ARMS = CONTROLS + NEW
SLICES = (*LEVELS, "total", "common98")


def rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def history():
    old = rows(prior.STUDY / "paired.csv")
    if csv_bytes(prior.metrics(old)) != (prior.STUDY / "metrics.csv").read_bytes():
        raise ValueError("Control mismatch")
    return old


def common(row):
    return all(row[a] not in OK for a in prior.ARMS)


def validate(pairs):
    old = history()
    for i, (p, d) in enumerate(zip(pairs, old, strict=True), 1):
        if (
            int(p["pair"]) != i
            or p["level"] != d["level"]
            or int(p["common98"]) != common(d)
        ):
            raise ValueError("Changed pairing")
        for a in CONTROLS:
            if p[a] != d[a] or p[a + "_cm"] != d[a + "_cm"]:
                raise ValueError("Changed control")
        for a in NEW:
            cm = float(p[a + "_cm"])
            if (
                p[a] not in STATUSES
                or not 0 <= cm <= 1
                or (p[a] == "abstained" and cm != 0)
            ):
                raise ValueError("Invalid outcome")
        if any(
            int(p[k]) not in (0, 1) for k in ("alternative", "clarification", "planned")
        ):
            raise ValueError("Invalid flags")
    if sum(int(p["common98"]) for p in pairs) != 98:
        raise ValueError("Wrong subgroup")


def subset(pairs, level):
    return [
        r
        for r in pairs
        if level == "total"
        or level == r["level"]
        or (level == "common98" and int(r["common98"]))
    ]


def metrics(pairs):
    validate(pairs)
    out = []
    vs = []
    tests = {}
    for level in SLICES:
        group = subset(pairs, level)
        n = len(group)
        for a in ARMS:
            c = Counter(p[a] for p in group)
            acc = sum(c[k] for k in OK)
            out.append(
                dict(
                    level=level,
                    arm=a,
                    n=n,
                    accepted=acc,
                    accepted_pct=f"{100 * acc / n:.2f}",
                    exact=c["exato"],
                    superset=c["superset"],
                    series=c["series"],
                    executed=acc + c["mismatch"],
                    mismatch=c["mismatch"],
                    abstained=c["abstained"],
                    timeout=c["timeout"],
                    other_failure=c["failed"],
                    cm_pct=f"{100 * fsum(float(p[a + '_cm']) for p in group) / n:.6f}",
                )
            )
        for a in NEW:
            for b in CONTROLS:
                gains = sum(p[a] in OK and p[b] not in OK for p in group)
                losses = sum(p[a] not in OK and p[b] in OK for p in group)
                vs.append(
                    dict(
                        level=level,
                        arm=a,
                        control=b,
                        n=n,
                        gains=gains,
                        losses=losses,
                        ties=n - gains - losses,
                        delta_pp=f"{100 * (gains - losses) / n:.2f}",
                        exact_gains=sum(
                            p[a] == "exato" and p[b] != "exato" for p in group
                        ),
                        exact_losses=sum(
                            p[a] != "exato" and p[b] == "exato" for p in group
                        ),
                        p="",
                        p_holm="",
                    )
                )
                if level == "total":
                    tests[a, b] = mcnemar(gains, losses)
    adjusted = holm(tests)
    for row in vs:
        if row["level"] == "total":
            key = row["arm"], row["control"]
            row.update(p=f"{tests[key]:.9g}", p_holm=f"{adjusted[key]:.9g}")
    return out, vs


def check_usage(records):
    # Prices in billionths of a dollar. These are aggregated, not per-call tokens.
    index = {(u["arm"], u["level"]): u for u in records}
    if len(index) != len(records) or set(index) != {
        (a, bucket) for a in ARMS for bucket in (*LEVELS, "total")
    }:
        raise ValueError("Missing usage")
    for (a, level), row in index.items():
        if int(row["n"]) != (400 if level == "total" else 100):
            raise ValueError("Usage denominator")
        regular = int(row["input"]) - int(row["cached"]) - int(row["written"])
        writes = int(row["written"]) - int(row["long_write"])
        costs = [
            regular,
            int(row["cached"]),
            writes,
            int(row["long_write"]),
            int(row["output"]),
        ]
        if min(costs) < 0 or Decimal(row["usd"]) != Decimal(
            sum(v * w for v, w in zip(costs, (100, 10, 125, 250, 500), strict=True))
        ).scaleb(-9):
            raise ValueError("Token ledger")
        if level == "total":
            for k in (
                "input",
                "cached",
                "written",
                "long_write",
                "output",
                "usd",
                "reused",
                "edited",
            ):
                if Decimal(row[k]) != sum(
                    Decimal(index[a, bucket][k]) for bucket in LEVELS
                ):
                    raise ValueError("Usage total")
    for prev in rows(prior.STUDY / "usage.csv"):
        if prev["arm"] in CONTROLS and index[prev["arm"], prev["level"]] != prev:
            raise ValueError("Historical usage drift")


def verify(study=STUDY):
    pairs = rows(study / "paired.csv")
    results, tests = metrics(pairs)
    for name, expected in [("metrics", results), ("contrasts", tests)]:
        if csv_bytes(expected) != (study / f"{name}.csv").read_bytes():
            raise ValueError("Published results differ")
    check_usage(rows(study / "usage.csv"))
    for r in tests:
        if r["level"] == "total":
            print(
                r["arm"],
                r["control"],
                r["gains"],
                r["losses"],
                r["delta_pp"],
                r["p_holm"],
            )
    for level in ("total", "common98"):
        group = subset(pairs, level)
        print(level, Counter(sum(p[a] in OK for a in NEW) for p in group))
        print(
            "Fields",
            {
                k: sum(int(p[k]) for p in group)
                for k in ("alternative", "clarification", "planned")
            },
        )
    return results, tests


if __name__ == "__main__":
    verify()
