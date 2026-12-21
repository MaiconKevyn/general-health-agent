"""Reconstruct the G.1 outcomes offline with the Python standard library."""

import csv
from collections import Counter
from pathlib import Path
from statistics import fmean

from .discovery_tables import mcnemar
from .qwen_tables import ACCEPTED, LEVELS
from .tables import csv_bytes

STUDY = Path(__file__).resolve().parents[1] / "experiments/2026-12-20-g1"


def validate(rows):
    if len(rows) != 400 or [int(r["position"]) for r in rows] != list(range(400)):
        raise ValueError("Expected 400 aligned pairs")
    if Counter(r["level"] for r in rows) != dict.fromkeys(LEVELS, 100):
        raise ValueError("Unbalanced difficulty")
    for r in rows:
        first, last = r["initial_check"], r["final_check"]
        if not {first, last} <= {"ok", "error", "blocked", "no_sql"}:
            raise ValueError("Unexpected check")
        revised = int(r["revised"])
        if revised != int(first == "error") or (not revised and first != last):
            raise ValueError("Invalid retry")
        if first == "ok" and (r["d1"], r["d1_cm"]) != (r["g1"], r["g1_cm"]):
            raise ValueError("Valid input changed")
        if (last == "ok") == (r["g1"] in {"invalid", "abstained"}):
            raise ValueError("Unchecked SQL or missing execution")
        for arm in ("d1", "g1"):
            if (
                not 0 <= float(r[arm + "_cm"]) <= 1
                or not r[arm].isascii()
                or not r[arm].isalpha()
            ):
                raise ValueError("Bad outcome")
        for key in ("input", "output", "s"):
            field = r["repair_" + key]
            if (
                (field != "") != bool(revised)
                or (revised and float(field) < 0)
                or float(r["initial_" + key]) < 0
            ):
                raise ValueError("Inconsistent usage")


def metrics(rows):
    validate(rows)
    result = []
    for level in ("total", *LEVELS):
        group = [r for r in rows if level == "total" or r["level"] == level]
        n = len(group)
        for arm in ("d1", "g1"):
            counts = Counter(r[arm] for r in group)
            accepted = sum(counts[k] for k in ACCEPTED)
            executed = accepted + counts["mismatch"]
            gains = sum(r[arm] in ACCEPTED and r["d1"] not in ACCEPTED for r in group)
            losses = sum(r["d1"] in ACCEPTED and r[arm] not in ACCEPTED for r in group)
            result.append(
                dict(
                    level=level,
                    arm=arm,
                    n=n,
                    accepted=accepted,
                    ex_pct=f"{100 * accepted / n:.2f}",
                    exact=counts["exato"],
                    superset=counts["superset"],
                    series=counts["series"],
                    executed=executed,
                    mismatch=counts["mismatch"],
                    abstained=counts["abstained"],
                    failed=n - executed - counts["abstained"],
                    timeout=counts["timeout"],
                    cm_pct=f"{100 * fmean(float(r[arm + '_cm']) for r in group):.6f}",
                    gains=gains,
                    losses=losses,
                    delta_pp=f"{100 * (gains - losses) / n:.2f}",
                    p_exact=f"{mcnemar(gains, losses):.9g}"
                    if arm == "g1" and level == "total"
                    else "",
                )
            )
    return result


def diagnostics(rows):
    result = []
    for level in ("total", *LEVELS):
        group = [r for r in rows if level == "total" or r["level"] == level]
        repairs = [r for r in group if int(r["revised"])]
        result.append(
            dict(
                level=level,
                initial_ok=sum(r["initial_check"] == "ok" for r in group),
                blocked=sum(r["initial_check"] == "blocked" for r in group),
                no_sql=sum(r["initial_check"] == "no_sql" for r in group),
                attempts=len(repairs),
                passed=sum(r["final_check"] == "ok" for r in repairs),
                executed=sum(r["g1"] in ACCEPTED | {"mismatch"} for r in repairs),
                accepted=sum(r["g1"] in ACCEPTED for r in repairs),
                initial_input=sum(int(r["initial_input"]) for r in group),
                initial_output=sum(int(r["initial_output"]) for r in group),
                repair_input=sum(int(r["repair_input"]) for r in repairs),
                repair_output=sum(int(r["repair_output"]) for r in repairs),
                initial_s=f"{sum(float(r['initial_s']) for r in group):.3f}",
                repair_s=f"{sum(float(r['repair_s']) for r in repairs):.3f}",
                review_s=f"{sum(float(r['review_s']) for r in group):.3f}",
            )
        )
    return result


def publish(out, rows):
    for name, table in (
        ("outcomes", rows),
        ("metrics", metrics(rows)),
        ("diagnostics", diagnostics(rows)),
    ):
        (out / f"{name}.csv").write_bytes(csv_bytes(table))
    verify(out)


def verify(directory=STUDY):
    with (directory / "outcomes.csv").open() as f:
        rows = list(csv.DictReader(f))
    summary = metrics(rows)
    for name, table in (("metrics", summary), ("diagnostics", diagnostics(rows))):
        if csv_bytes(table) != (directory / f"{name}.csv").read_bytes():
            raise ValueError("Changed " + name)
    for r in summary[:2]:
        print(
            r["arm"],
            r["accepted"],
            r["executed"],
            r["gains"],
            r["losses"],
            r["p_exact"],
        )
    return summary


if __name__ == "__main__":
    verify()
