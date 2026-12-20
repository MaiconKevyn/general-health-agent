"""Reconstruct all external results without databases, prompts, SDK or network."""

from collections import Counter, defaultdict
import csv
import io
import itertools
import json
import random
import statistics

from .tables import (
    ROOT,
    COMBINED,
    STATUSES,
    FIELDS,
    aggregate,
    csv_bytes,
    paired,
    percent,
    sha,
)

STUDY = ROOT / "experiments/2026-12-19-transfer"
# Total, answerable, shared template instances, template count.
SPLITS = {"eicu": (1792, 1204, 819, 165), "mimic_iii": (1786, 1198, 848, 167)}
EXTRA = ("family", "shared", "full_match", "null_only", "over100", "linked")
COLUMNS = FIELDS + EXTRA


def cluster_ci(before, after, draws=10000):
    """Percentile interval for paired EX differences, resampling whole q_tag groups."""
    sums = defaultdict(int)
    sizes = Counter()
    for a, b in zip(before, after, strict=True):
        if a["family"] != b["family"] or a["ordinal"] != b["ordinal"]:
            raise ValueError("Unpaired template")
        k = a["family"]
        sizes[k] += 1
        sums[k] += int(b["status"] == "correct_sql") - int(a["status"] == "correct_sql")
    clusters = [(sums[k], sizes[k]) for k in sorted(sizes, key=int)]
    rng = random.Random(20261219)
    estimates = []
    for _ in range(draws):
        gains, ns = zip(*rng.choices(clusters, k=len(clusters)), strict=True)
        estimates.append(100 * sum(gains) / sum(ns))
    bounds = statistics.quantiles(estimates, n=40, method="inclusive")
    return round(bounds[0], 4), round(bounds[-1], 4)


def metrics(rows):
    s = aggregate(rows)
    # As in evaluate.py, a failed attempt is never scored as a refusal.
    n = s["answerable"]
    attempts = s["n"] - s["correct_abstention"] - s["missed"]
    pred_ans = n - s["missed"]
    hits = s["correct_sql"]
    s.update(
        f1_ans=percent(2 * pred_ans, n + attempts),
        f1_exec=percent(2 * hits, n + attempts),
        linked=sum(int(r["linked"]) > 0 for r in rows),
        full_hits=sum(int(r["full_match"]) for r in rows),
        truncation_changes=sum(
            (r["status"] == "correct_sql") != (r["full_match"] == "1") for r in rows
        ),
        nonnull_n=sum(r["answerable"] == "1" and r["null_only"] == "0" for r in rows),
        nonnull_hits=sum(
            r["status"] == "correct_sql" and r["null_only"] == "0" for r in rows
        ),
    )
    return s


def tables(raw):
    reader = csv.DictReader(io.StringIO(raw.decode()))
    if tuple(reader.fieldnames or ()) != COLUMNS:
        raise ValueError("Unexpected columns")
    groups = defaultdict(list)
    for r in reader:
        v, d = r["variant"], r["dataset"]
        group = groups[d, v]
        if (
            d not in SPLITS
            or d != r["db"]
            or v not in COMBINED
            or r["status"] not in STATUSES
            or int(r["ordinal"]) != len(group) + 1
            or r["answerable"] not in ("1", "0")
        ):
            raise ValueError("Corrupt or out-of-order decision")
        if (r["answerable"] == "1") != (int(r["family"]) > 0):
            raise ValueError("Bad family")
        group.append(r)
    results, pairs, subsets = [], [], []
    for d, (n, ans, shared, n_families) in SPLITS.items():
        selections = {}
        for v in COMBINED:
            rows = groups[d, v]
            ref = groups[d, "a"]
            if len(rows) != n:
                raise ValueError(f"Incomplete {d}/{v}")
            for a, b in zip(ref, rows, strict=True):
                if any(
                    a[k] != b[k]
                    for k in ("family", "shared", "answerable", "null_only", "over100")
                ):
                    raise ValueError("Changed provenance")
            yes = [r for r in rows if r["answerable"] == "1"]
            common = [r for r in yes if r["shared"] == "1"]
            if (
                len(yes) != ans
                or len(common) != shared
                or len({r["family"] for r in yes}) != n_families
            ):
                raise ValueError("Incorrect split counts")
            results.append(dict(dataset=d, variant=v, **metrics(rows)))
            selections[v] = {
                "all": rows,
                "answerable": yes,
                "unanswerable": [r for r in rows if r["answerable"] == "0"],
                "shared": common,
                "distinct": [r for r in yes if r["shared"] == "0"],
            }
            for name in ("shared", "distinct"):
                sub = selections[v][name]
                hits = sum(r["status"] == "correct_sql" for r in sub)
                subsets.append(
                    dict(
                        dataset=d,
                        variant=v,
                        subset=name,
                        n=len(sub),
                        families=len({r["family"] for r in sub}),
                        hits=hits,
                        ex_pct=percent(hits, len(sub)),
                    )
                )
        for old, new in itertools.combinations(COMBINED, 2):
            for name, a in selections[old].items():
                b = selections[new][name]
                stats = paired(a, b)
                ci = (
                    cluster_ci(a, b)
                    if (old, new, name) == ("a", "c3", "answerable")
                    else (None, None)
                )
                pairs.append(
                    dict(
                        dataset=d,
                        before=old,
                        after=new,
                        subset=name,
                        **stats,
                        lo95=ci[0],
                        hi95=ci[1],
                    )
                )
    return {
        "metrics.csv": csv_bytes(results),
        "paired.csv": csv_bytes(pairs),
        "templates.csv": csv_bytes(subsets),
    }


def verify(study=STUDY):
    manifest = json.loads((study / "manifest.json").read_text())
    for name, h in manifest["files"].items():
        if sha((study / name).read_bytes()) != h:
            raise ValueError(f"Changed {name}")
    for name, content in tables((study / "outcomes.csv").read_bytes()).items():
        if content != (study / name).read_bytes():
            raise ValueError(f"Cannot reproduce {name}")
    print(
        "Verified external decisions, paired contrasts, subgroup results and intervals."
    )


if __name__ == "__main__":
    verify()
