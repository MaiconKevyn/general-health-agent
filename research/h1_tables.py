"""Recompute H.1 paired gains, losses and resource use without the model or data."""

from collections import Counter
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from .discovery_tables import OK, holm, mcnemar
from .tables import csv_bytes
from .variability_tables import cost

STUDY = Path(__file__).resolve().parents[1] / "experiments/2026-12-21-h1"
EXPECTED = dict(sihrd9=100, spider=100, bird=100, ehrsql=80, eicu=67, mimic_iii=67)
HITS = OK | {"correct_sql"}
EXECUTED = HITS | {"mismatch", "wrong_result", "unanswerable_attempt"}
MISSES = {"abstained", "missed"}
LEDGER = ("input", "cached", "written", "long_write", "output")


def switches(rows, accepted):
    return (
        sum(r["base"] not in accepted and r["h1"] in accepted for r in rows),
        sum(r["base"] in accepted and r["h1"] not in accepted for r in rows),
    )


def summarize(rows):
    if len(rows) != 600:
        raise ValueError("Incomplete matrix")
    results = []
    resources = []
    pvalues = {}
    for name, n in EXPECTED.items():
        group = [r for r in rows if r["dataset"] == name]
        ctrl = "f6" if name == "sihrd9" else "f3"
        if sorted(int(r["pair"]) for r in group) != list(range(1, 101)) or any(
            r["control"] != ctrl or int(r["answerable"]) not in (0, 1) for r in group
        ):
            raise ValueError("Misaligned pairs")
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(a) != n:
            raise ValueError("Wrong denominator")
        gains, losses = switches(a, HITS)
        rg, rl = switches(u, {"correct_abstention"})
        pvalues[name] = mcnemar(gains, losses)
        row = dict(
            dataset=name,
            control=ctrl,
            n=n,
            gains=gains,
            losses=losses,
            delta_pp=f"{100 * (gains - losses) / n:.4f}",
            unanswerable=len(u),
            refusal_gains=rg,
            refusal_losses=rl,
        )
        for k in ("base", "h1"):
            hits = Counter(r[k] for r in a)
            refusals = Counter(r[k] for r in u)
            cm = [float(r[k + "_cm"]) for r in a]
            if any(not 0 <= v <= 1 for v in cm) or any(r[k + "_cm"] != "" for r in u):
                raise ValueError("Invalid component score")
            if set(refusals) - {
                "correct_abstention",
                "unanswerable_attempt",
                "sql_error",
                "invalid",
            }:
                raise ValueError("Bad refusal outcome")
            if name != "sihrd9" and set(hits) - {
                "correct_sql",
                "missed",
                "wrong_result",
                "sql_error",
                "invalid",
            }:
                raise ValueError("Bad SQLite outcome")
            if name == "sihrd9" and set(hits) - OK - {
                "mismatch",
                "abstained",
                "invalid",
                "timeout",
                "ValueError",
                "OverflowError",
                "BinderException",
                "ParserException",
                "NotImplementedException",
                "ConversionException",
                "InvalidInputException",
                "OutOfRangeException",
                "CatalogException",
            }:
                raise ValueError("Bad DuckDB outcome")
            success = sum(hits[s] for s in HITS)
            executed = sum(hits[s] for s in EXECUTED)
            missed = sum(hits[s] for s in MISSES)
            stats = dict(
                hits=success,
                ex=f"{100 * success / n:.4f}",
                cm=f"{100 * mean(cm):.4f}",
                executed=executed,
                missed=missed,
                failures=n - executed - missed,
                exact=hits["exato"] if name == "sihrd9" else "",
                refused=refusals["correct_abstention"],
                attempts=refusals["unanswerable_attempt"] + refusals["sql_error"],
                invalid_u=refusals["invalid"],
            )
            row.update({k + "_" + key: value for key, value in stats.items()})
            times = sorted(float(r[k + "_elapsed_s"]) for r in group)
            tokens = Counter()
            usd = Decimal(0)
            for r in group:
                counts = {key: int(r[k + "_" + key]) for key in LEDGER}
                if cost(counts) != Decimal(r[k + "_usd"]):
                    raise ValueError("Usage drift")
                tokens.update(counts)
                usd += cost(counts)
            resources.append(
                dict(
                    dataset=name,
                    arm=k if k == "h1" else ctrl,
                    **tokens,
                    usd=f"{usd:.9f}",
                    median_s=f"{median(times):.4f}",
                    p95_s=f"{times[94]:.4f}",
                )
            )
        results.append(row)
    adjusted = holm(pvalues)
    for r in results:
        name = r["dataset"]
        r.update(p=f"{pvalues[name]:.6f}", p_holm=f"{adjusted[name]:.6f}")
    return results, resources


def verify():
    receipt = json.loads((STUDY / "receipts.json").read_text())
    for key in ("paired.csv", "usage.csv", "metrics.csv"):
        if sha256((STUDY / key).read_bytes()).hexdigest() != receipt["tables"][key]:
            raise ValueError("Table hash mismatch")
    if (
        sha256((STUDY / "protocol.md").read_bytes()).hexdigest()
        != receipt["config"]["protocol"]
    ):
        raise ValueError("Protocol hash mismatch")
    with (STUDY / "paired.csv").open() as f:
        results, resources = summarize(list(csv.DictReader(f)))
    for filename, rows in (("metrics.csv", results), ("usage.csv", resources)):
        if csv_bytes(rows) != (STUDY / filename).read_bytes():
            raise ValueError("Stale table: " + filename)
    return results, resources


if __name__ == "__main__":
    print(csv_bytes(verify()[0]).decode(), end="")
