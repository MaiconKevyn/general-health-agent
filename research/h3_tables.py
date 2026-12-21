"""Validate H.3 paired comparisons and usage without a database or API."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from . import h2_tables as prior
from .discovery_tables import mcnemar, holm
from .tables import csv_bytes
from .variability_tables import cost

STUDY = prior.STUDY.parent / "2026-12-21-h3"
FILES = ("metrics.csv", "contrasts.csv", "coverage.csv", "usage.csv")
FLAGS = (
    "orphan",
    "fanout",
    "null_loss",
    "supplement",
    "reviewed",
    "changed",
    "invalid_review",
)


def combine(rows):
    prior.verify()
    history = prior.combine(prior.history(), prior.sem.rows(prior.STUDY / "paired.csv"))
    combined = []
    for current, hist in zip(rows, history, strict=True):
        if current["dataset"] != hist["dataset"] or int(current["pair"]) != int(
            hist["pair"]
        ):
            raise ValueError("Misaligned pair")
        flags = {k: int(current[k]) for k in FLAGS}
        if (
            not set(flags.values()) <= {0, 1}
            or flags["changed"] + flags["invalid_review"] > flags["reviewed"]
        ):
            raise ValueError("Invalid review")
        if (
            not 0
            <= int(current["incomplete"])
            <= int(current["probed"])
            <= min(4, int(current["joins"]))
        ):
            raise ValueError("Invalid probe count")
        if flags["reviewed"] and not (
            flags["orphan"] or flags["fanout"] or flags["null_loss"]
        ):
            raise ValueError("No review signal")
        if not flags["changed"] and any(
            current["draft" + s] != current["h3" + s] for s in ("", "_cm")
        ):
            raise ValueError("Unchanged draft scored differently")
        for arm in ("draft", "h3"):
            status = current[arm]
            if int(hist["answerable"]):
                if not 0 <= float(current[arm + "_cm"]) <= 1 or status in (
                    "unanswerable_attempt",
                    "correct_abstention",
                ):
                    raise ValueError("Bad execution score")
            elif current[arm + "_cm"] != "" or status not in (
                "correct_abstention",
                "sql_error",
                "invalid",
                "unanswerable_attempt",
            ):
                raise ValueError("Invalid refusal score")
        combined.append(hist | current | flags)
    return combined


def ledger(name, group, stage):
    tokens = Counter()
    usd = Decimal(0)
    times = []
    for row in group:
        counts = {key: int(row[stage + "_" + key]) for key in prior.old.LEDGER}
        amount = Decimal(row[stage + "_usd"])
        elapsed = float(row[stage + "_elapsed_s"])
        if cost(counts) != amount or elapsed < 0:
            raise ValueError("Usage drift")
        if stage == "review" and not row["reviewed"]:
            if any(counts.values()) or elapsed:
                raise ValueError("Unexpected review usage")
            continue
        tokens.update(counts)
        times.append(elapsed)
        usd += amount
    return dict(
        dataset=name,
        stage=stage,
        calls=len(times),
        **{k: tokens[k] for k in prior.old.LEDGER},
        usd=f"{usd:.9f}",
        median_s=f"{median(times):.4f}" if times else "",
    )


def summarize(rows):
    data = combine(rows)
    metrics, comparisons, coverage, usage = [], [], [], []
    tests = {}
    for name, n in prior.old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(group) != 100 or len(a) != n:
            raise ValueError("Wrong cohort")
        arms = (["f3"] if name == "sihrd9" else []) + ["base", "h2", "draft", "h3"]
        for arm in arms:
            label = group[0]["control"] if arm == "base" else arm
            hits = Counter(r[arm] for r in a)
            accepted = sum(hits[k] for k in prior.old.HITS)
            executed = sum(hits[k] for k in prior.old.EXECUTED)
            missed = sum(hits[k] for k in prior.old.MISSES)
            refused = sum(r[arm] == "correct_abstention" for r in u)
            invalid = sum(r[arm] == "invalid" for r in u)
            metrics.append(
                dict(
                    dataset=name,
                    arm=label,
                    n=n,
                    accepted=accepted,
                    ex=f"{100 * accepted / n:.4f}",
                    cm=f"{100 * mean(float(r[arm + '_cm']) for r in a):.4f}",
                    exact=hits["exato"] if name == "sihrd9" else "",
                    executed=executed,
                    missed=missed,
                    failures=n - missed - executed,
                    unanswerable=len(u),
                    refused=refused,
                    attempts=len(u) - refused - invalid,
                    invalid_u=invalid,
                )
            )
            if arm == "h3":
                continue
            g, loss = prior.changes(a, arm, "h3")
            rg, rl = prior.changes(u, arm, "h3", {"correct_abstention"})
            if arm == "draft":
                tests[name] = mcnemar(g, loss)
            comparisons.append(
                dict(
                    dataset=name,
                    control=label,
                    n=n,
                    gains=g,
                    losses=loss,
                    delta_pp=f"{100 * (g - loss) / n:.4f}",
                    refusal_gains=rg,
                    refusal_losses=rl,
                )
            )
        coverage.append(
            dict(
                dataset=name,
                with_join=sum(int(r["joins"]) > 0 for r in group),
                checked=sum(int(r["probed"]) > 0 for r in group),
                **{
                    k: sum(int(r[k]) for r in group)
                    for k in ("joins", "probed", "incomplete", "probe_errors", *FLAGS)
                },
                probe_s=f"{sum(Decimal(str(r['probe_s'])) for r in group):.6f}",
            )
        )
        usage.extend(ledger(name, group, s) for s in ("draft", "review"))
    adjusted = holm(tests)
    for r in comparisons:
        name = r["dataset"]
        r.update(
            p=f"{tests[name]:.6f}" if r["control"] == "draft" else "",
            p_holm=f"{adjusted[name]:.6f}" if r["control"] == "draft" else "",
        )
    return metrics, comparisons, coverage, usage


def verify():
    receipt = json.loads((STUDY / "receipts.json").read_text())
    for k in ("protocol.md", "paired.csv", *FILES):
        if sha256((STUDY / k).read_bytes()).hexdigest() != receipt["hashes"][k]:
            raise ValueError("Changed study")
    results = summarize(prior.sem.rows(STUDY / "paired.csv"))
    for k, records in zip(FILES, results, strict=True):
        if (STUDY / k).read_bytes() != csv_bytes(records):
            raise ValueError("Stale table")
    return results


def export(out):
    from healthbench.prepare import digest
    from healthbench.run import freeze, read
    from . import h3
    from .variability_generate import private

    out = private(out)
    h3.seal(out)
    dest = out / "results"
    dest.mkdir(exist_ok=True)
    rows = prior.sem.rows(out / "h3-paired.csv")
    for row, draft in zip(rows, prior.sem.rows(out / "paired.csv"), strict=True):
        if any(row[k] != draft[k] for k in ("dataset", "pair")) or any(
            row["draft" + k] != draft["h2" + k] for k in ("", "_cm")
        ):
            raise ValueError("Draft mismatch")
    results = summarize(rows)
    (dest / "paired.csv").write_bytes(csv_bytes(rows))
    for filename, records in zip(FILES, results, strict=True):
        (dest / filename).write_bytes(csv_bytes(records))
    freeze(
        dest / "receipts.json",
        dict(
            draft=read(out / "config.json"),
            study=read(out / "h3-protocol.json"),
            reviews=read(out / "review-config.json"),
            scoring=read(out / "h3-scoring.json"),
            hashes={
                "protocol.md": digest(STUDY / "protocol.md"),
                **{k: digest(dest / k) for k in ("paired.csv", *FILES)},
            },
        ),
    )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    for records in export(args.export) if args.export else verify():
        print(csv_bytes(records).decode())
