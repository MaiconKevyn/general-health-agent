"""Reproduce D.1 and its same-generation control using only the standard library."""

import argparse
import csv
import io
import json
import math
import random
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from .tables import ROOT, COMBINED, SIZES, csv_bytes, sha, tables, percent

STUDY = ROOT / "experiments/2026-12-19-d1"
DESIGN = {**COMBINED, "c3r": "baseline-d1-raw", "d1": "baseline-d1"}
SEED = 20261219
DRAWS = 10000


def read_rows(content):
    return list(csv.DictReader(io.StringIO(content.decode())))


def bootstrap(rows, draws=DRAWS):
    """Resample intact annotated template families. Weight each question equally."""
    families = defaultdict(list)
    for row in rows:
        if not row["family"]:
            raise ValueError("Missing clinical family")
        families[row["family"]].append(int(row["delta"]))
    blocks = [(sum(values), len(values)) for values in families.values()]
    rng = random.Random(SEED)
    distribution = []
    for _ in range(draws):
        total = denom = 0
        for gain, n in rng.choices(blocks, k=len(blocks)):
            total += gain
            denom += n
        distribution.append(100 * total / denom)
    distribution.sort()
    return dict(
        families=len(blocks),
        improved=sum(g > 0 for g, n in blocks),
        worse=sum(g < 0 for g, n in blocks),
        seed=SEED,
        draws=draws,
        delta_pp=percent(sum(g for g, n in blocks), len(rows)),
        low_pp=round(distribution[math.ceil(0.025 * draws) - 1], 4),
        high_pp=round(distribution[math.ceil(0.975 * draws) - 1], 4),
    )


def build(data, trace):
    output = tables(data, DESIGN)
    # No additional cells in the historical 2 x 2 design.
    output.pop("patterns.csv")
    output.pop("factorial.csv")
    items = read_rows(data)
    raw = [r for r in items if r["variant"] == "c3r"]
    final = [r for r in items if r["variant"] == "d1"]
    changes = read_rows(trace)
    grouped = defaultdict(list)
    for a, b, c in zip(raw, final, changes, strict=True):
        if any(a[k] != b[k] for k in a if k not in ("status", "variant")) or any(
            a[k] != c[k] for k in ("dataset", "ordinal", "answerable")
        ):
            raise ValueError("Mismatched responses")
        if (
            a["status"] in ("missed", "correct_abstention", "invalid")
            or b["status"] in ("missed", "correct_abstention", "invalid")
        ) and a["status"] != b["status"]:
            raise ValueError("Abstention changed")
        if c["status"] != "changed" and a["status"] != b["status"]:
            raise ValueError(
                f"Scoring drift on unchanged SQL: {a['dataset']} {a['ordinal']}"
            )
        c["delta"] = int(b["status"] == "correct_sql") - int(
            a["status"] == "correct_sql"
        )
        grouped[c["dataset"]].append(c)
    summary = []
    for dataset, size in SIZES.items():
        group = grouped[dataset]
        if len(group) != size:
            raise ValueError("Incomplete trace")
        durations = sorted(float(r["ms"]) for r in group)
        touched = [float(r["ms"]) for r in group if int(r["checks"])]
        counts = Counter(r["status"] for r in group)
        summary.append(
            dict(
                dataset=dataset,
                n=size,
                checked=len(touched),
                changed=counts["changed"],
                replacements=sum(int(r["replaced"]) for r in group),
                ambiguous=sum(int(r["ambiguous"]) for r in group),
                fallback=counts["fallback"],
                budget=counts["budget"],
                gained=sum(r["delta"] == 1 for r in group),
                lost=sum(r["delta"] == -1 for r in group),
                unchanged_correctness=sum(
                    r["delta"] == 0 and r["status"] == "changed" for r in group
                ),
                median_ms=round(statistics.median(durations), 4),
                p95_ms=durations[math.ceil(size * 0.95) - 1],
                checked_median_ms=round(statistics.median(touched), 4)
                if touched
                else None,
                total_ms=round(sum(durations), 4),
            )
        )
    output["validation.csv"] = csv_bytes(summary)
    output["clinical_bootstrap.csv"] = csv_bytes(
        [bootstrap([r for r in grouped["ehrsql"] if r["answerable"] == "1"])]
    )
    return output


def verify(study=STUDY):
    manifest = json.loads((study / "manifest.json").read_text())
    if manifest["schema_version"] != "d1-v1" or set(manifest["runs"]) != set(DESIGN):
        raise ValueError("Unexpected D.1 study")
    files = {k: (study / k).read_bytes() for k in manifest["files"]}
    if any(sha(v) != manifest["files"][k] for k, v in files.items()):
        raise ValueError("File checksum mismatch")
    generated = build(files["outcomes.csv"], files["trace.csv"])
    for k, v in generated.items():
        if files[k] != v:
            raise ValueError(f"Table mismatch: {k}")
    print(
        generated["validation.csv"].decode(),
        generated["clinical_bootstrap.csv"].decode(),
        sep="",
    )
    print("Verified paired D.1 study. C.3r and D.1 share generation costs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=STUDY)
    verify(parser.parse_args().study)
