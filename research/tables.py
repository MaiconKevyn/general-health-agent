"""Recompute the study tables using only the Python standard library."""

import argparse
import csv
import hashlib
import io
import itertools
import json
import math
import statistics
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from .ablation import factorial, patterns

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / "experiments/2026-12-19"
VARIANTS = {"a": "baseline", "b": "baseline-b", "b2": "baseline-b2"}
ABLATION = {
    "a": "baseline",
    "b": "baseline-b",
    "b1": "baseline-b1",
    "b2": "baseline-b2",
}
PROJECTION = {**ABLATION, "c1": "baseline-c1"}
RANKING = {**PROJECTION, "c2": "baseline-c2"}
RANKING_STUDY = ROOT / "experiments/2026-12-19-c2"
COMBINED = {**RANKING, "c3": "baseline-c3"}
COMBINED_STUDY = ROOT / "experiments/2026-12-19-c3"
DESIGNS = {1: VARIANTS, 2: ABLATION, 3: PROJECTION, 4: RANKING, 5: COMBINED}
PROJECTION_STUDY = ROOT / "experiments/2026-12-19-c1"
ABLATION_STUDY = ROOT / "experiments/2026-12-19-b1"
SIZES = {"spider": 1034, "bird": 500, "ehrsql": 1163}
STATUSES = (
    "correct_sql",
    "wrong_result",
    "sql_error",
    "missed",
    "invalid",
    "correct_abstention",
    "unanswerable_attempt",
)
FIELDS = (
    "variant",
    "dataset",
    "ordinal",
    "db",
    "answerable",
    "status",
    "elapsed_s",
    "input",
    "output",
    "usd",
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def csv_bytes(records):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue().encode()


def percent(n, d):
    return round(100 * n / d, 4) if d else None


def aggregate(rows):
    counts = Counter(r["status"] for r in rows)
    n = len(rows)
    ans = sum(r["answerable"] == "1" for r in rows)
    hit = counts["correct_sql"]
    correct = hit + counts["correct_abstention"]
    attempted = n - counts["missed"] - counts["invalid"] - counts["correct_abstention"]
    errors = n - correct - counts["missed"]
    latency = sorted(float(r["elapsed_s"]) for r in rows)
    return dict(
        n=n,
        answerable=ans,
        ex_pct=percent(hit, ans),
        coverage_pct=percent(attempted, n),
        recall_abstention_pct=percent(counts["correct_abstention"], n - ans),
        rs0=percent(correct, n) if n > ans else None,
        rs10=percent(correct - 10 * errors, n) if n > ans else None,
        **{s: counts[s] for s in STATUSES},
        input=sum(int(r["input"]) for r in rows),
        output=sum(int(r["output"]) for r in rows),
        usd=sum(Decimal(r["usd"]) for r in rows).quantize(Decimal("0.000000001")),
        p50_s=round(statistics.median(latency), 6),
        p95_s=latency[math.ceil(0.95 * n) - 1],
    )


def paired(before, after):
    if len(before) != len(after) or not before:
        raise ValueError("Empty or incomplete pair")
    wins = losses = 0
    for a, b in zip(before, after, strict=True):
        if any(a[k] != b[k] for k in ("dataset", "ordinal", "db", "answerable")):
            raise ValueError("Misaligned cases")
        old = a["status"] in ("correct_sql", "correct_abstention")
        new = b["status"] in ("correct_sql", "correct_abstention")
        wins += new and not old
        losses += old and not new
    return dict(
        n=len(before),
        gained=wins,
        lost=losses,
        net=wins - losses,
        delta_pp=percent(wins - losses, len(before)),
    )


def study_variants(manifest):
    variants = DESIGNS.get(manifest["schema_version"])
    if not variants or set(manifest["runs"]) != set(variants):
        raise ValueError("Incompatible study design")
    return variants


def tables(data, variants=VARIANTS):
    source = csv.DictReader(io.StringIO(data.decode()))
    if tuple(source.fieldnames or ()) != FIELDS:
        raise ValueError("Unexpected columns")
    groups = defaultdict(list)
    for row in source:
        v, d = row["variant"], row["dataset"]
        if (
            v not in variants
            or d not in SIZES
            or row["status"] not in STATUSES
            or row["answerable"] not in ("0", "1")
        ):
            raise ValueError("Unknown experiment or outcome")
        if str(len(groups[v, d]) + 1) != row["ordinal"]:
            raise ValueError("Unordered or duplicate observation")
        groups[v, d].append(row)
    results = []
    databases = []
    transitions = []
    for d, size in SIZES.items():
        for v in variants:
            rows = groups[v, d]
            if len(rows) != size:
                raise ValueError(f"Incomplete {v}/{d}")
            results.append(dict(variant=v, dataset=d, **aggregate(rows)))
            for db in sorted({r["db"] for r in rows}):
                databases.append(
                    dict(
                        variant=v,
                        dataset=d,
                        db=db,
                        **aggregate([r for r in rows if r["db"] == db]),
                    )
                )
        for old, new in itertools.combinations(variants, 2):
            left, right = groups[old, d], groups[new, d]
            for name, value in (
                ("all", None),
                ("answerable", "1"),
                ("unanswerable", "0"),
            ):
                a, b = (
                    [r for r in group if value is None or r["answerable"] == value]
                    for group in (left, right)
                )
                if a or b:
                    transitions.append(
                        dict(
                            dataset=d,
                            before=old,
                            after=new,
                            subset=name,
                            **paired(a, b),
                        )
                    )
    artifacts = {
        "metrics.csv": csv_bytes(results),
        "by_database.csv": csv_bytes(databases),
        "paired.csv": csv_bytes(transitions),
    }
    if "b1" in variants:
        joint = patterns(groups, SIZES, [v for v in variants if v != "a"])
        artifacts["patterns.csv"] = csv_bytes(joint)
        if "c3" in variants:
            artifacts["factorial.csv"] = csv_bytes(factorial(joint))
    return artifacts


def verify(study, output=None):
    manifest = json.loads((study / "manifest.json").read_text())
    data = (study / "outcomes.csv").read_bytes()
    hashes = manifest["files"]
    if sha(data) != hashes["outcomes.csv"]:
        raise ValueError("Changed outcomes")
    generated = tables(data, study_variants(manifest))
    for name, content in generated.items():
        if sha(content) != hashes[name] or (study / name).read_bytes() != content:
            raise ValueError(f"Table mismatch: {name}")
    if output:
        output.mkdir(parents=True, exist_ok=False)
        for name, content in generated.items():
            (output / name).write_bytes(content)
    for r in csv.DictReader(io.StringIO(generated["metrics.csv"].decode())):
        print(
            f"{r['dataset']:8} {r['variant']:2} {r['correct_sql']}/{r['answerable']} EX={r['ex_pct']}%"
        )
    print("Verified outcomes, metrics, database breakdown and paired comparisons.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, default=DEFAULT)
    p.add_argument(
        "--output", type=Path, help="New folder for independently regenerated tables"
    )
    args = p.parse_args()
    verify(args.study, args.output)
