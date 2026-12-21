"""Reconstruct H.2 from the public non-textual pairs, without API or databases."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from . import h1_tables as old, sample100, semantics_tables as sem
from .discovery_tables import holm, mcnemar
from .tables import csv_bytes
from .variability_tables import cost

STUDY = old.STUDY.parent / "2026-12-21-h2"
FILES = ("metrics.csv", "contrasts.csv", "usage.csv", "replay.csv")


def changes(group, first, second, accepted=old.HITS):
    return old.switches([dict(base=r[first], h1=r[second]) for r in group], accepted)


def history():
    old.verify()
    previous = sem.rows(old.STUDY / "paired.csv")
    full = sem.rows(sem.STUDY / "paired.csv")
    sem.validate(full)
    selected = sample100.positions("sihrd9", [r["level"] for r in full])
    for r in previous:
        if r["dataset"] == "sihrd9":
            item = full[selected[int(r["pair"]) - 1]]
            status = r["base"] if r["base"] in sem.STATUSES else "failed"
            if item["f6"] != status or item["f6_cm"] != r["base_cm"]:
                raise ValueError("F.6 alignment")
            r["f3"] = item["f3"]
            r["f3_cm"] = item["f3_cm"]
    return previous


def combine(previous, rows):
    if len(rows) != 600:
        raise ValueError("Incomplete results")
    paired = []
    for a, b in zip(previous, rows, strict=True):
        if a["dataset"] != b["dataset"] or int(a["pair"]) != int(b["pair"]):
            raise ValueError("Misaligned case")
        active = b["route"] == "competing"
        if b["route"] not in ("no_time", "no_schema", "no_competition", "competing"):
            raise ValueError("Unrecognized route")
        if b["h2"] != "invalid" and active != (b["check"] != "off"):
            raise ValueError("Inconsistent route")
        if int(a["answerable"]):
            if not 0 <= float(b["h2_cm"]) <= 1 or b["h2"] in {
                "correct_abstention",
                "unanswerable_attempt",
            }:
                raise ValueError("Invalid answerable outcome")
        elif b["h2_cm"] != "" or b["h2"] not in {
            "correct_abstention",
            "unanswerable_attempt",
            "sql_error",
            "invalid",
        }:
            raise ValueError("Invalid refusal")
        paired.append(dict(a, **b, replay=a["h1" if active else "base"]))
    return paired


def summarize(rows):
    data = combine(history(), rows)
    metrics, contrasts, usage, replay = [], [], [], []
    tests = {}
    for name, n in old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        ctrl = group[0]["control"]
        active = sum(r["route"] == "competing" for r in group)
        if len(a) != n or len(group) != 100:
            raise ValueError("Bad denominator")
        arms = ["base", "h1", "h2"]
        if name == "sihrd9":
            arms.insert(0, "f3")
        for arm in arms:
            hits = Counter(r[arm] for r in a)
            refusals = Counter(r[arm] for r in u)
            accepted = sum(hits[k] for k in old.HITS)
            executed = sum(hits[k] for k in old.EXECUTED)
            missed = sum(hits[k] for k in old.MISSES)
            label = ctrl if arm == "base" else arm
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
                    refused=refusals["correct_abstention"],
                    attempts=refusals["unanswerable_attempt"] + refusals["sql_error"],
                    invalid_u=refusals["invalid"],
                )
            )
            if arm == "h2":
                continue
            g, lost = changes(a, arm, "h2")
            rg, rl = changes(u, arm, "h2", {"correct_abstention"})
            on = [r for r in a if r["route"] == "competing"]
            ag, al = changes(on, arm, "h2")
            if arm != "f3":
                tests[name, label] = mcnemar(g, lost)
            contrasts.append(
                dict(
                    dataset=name,
                    control=label,
                    n=n,
                    gains=g,
                    losses=lost,
                    delta_pp=f"{100 * (g - lost) / n:.4f}",
                    on_n=len(on),
                    on_gains=ag,
                    on_losses=al,
                    off_gains=g - ag,
                    off_losses=lost - al,
                    refusal_gains=rg,
                    refusal_losses=rl,
                )
            )
        tokens = Counter()
        amount = Decimal(0)
        for r in group:
            counts = {k: int(r[k]) for k in old.LEDGER}
            if Decimal(r["usd"]) != cost(counts):
                raise ValueError("Usage mismatch")
            tokens.update(counts)
            amount += cost(counts)
        times = sorted(float(r["elapsed_s"]) for r in group)
        usage.append(
            dict(
                dataset=name,
                active=active,
                **tokens,
                usd=f"{amount:.9f}",
                median_s=f"{median(times):.4f}",
                p95_s=f"{times[94]:.4f}",
            )
        )
        gains, losses = changes(a, "replay", "h2")
        replay.append(
            dict(
                dataset=name,
                active=active,
                n=n,
                replay_hits=sum(r["replay"] in old.HITS for r in a),
                replay_refused=sum(r["replay"] == "correct_abstention" for r in u),
                fresh_gains=gains,
                fresh_losses=losses,
            )
        )
    adjusted = holm(tests)
    for r in contrasts:
        pair = r["dataset"], r["control"]
        r["p"] = f"{tests[pair]:.6f}" if pair in tests else ""
        r["p_holm"] = f"{adjusted[pair]:.6f}" if pair in tests else ""
    return metrics, contrasts, usage, replay


def verify():
    receipt = json.loads((STUDY / "receipts.json").read_text())
    for key in ("paired.csv", "protocol.md", *FILES):
        if sha256((STUDY / key).read_bytes()).hexdigest() != receipt["hashes"][key]:
            raise ValueError("Hash mismatch")
    result = summarize(sem.rows(STUDY / "paired.csv"))
    for filename, records in zip(FILES, result, strict=True):
        if csv_bytes(records) != (STUDY / filename).read_bytes():
            raise ValueError("Stale table")
    return result


def export(out):
    from healthbench.prepare import digest
    from healthbench.run import freeze, read
    from . import h2
    from .variability_generate import private

    out = private(out)
    _, routes = h2.load(out)
    rows = sem.rows(out / "paired.csv")
    if any(r["route"] != routes[r["dataset"]][int(r["pair"]) - 1] for r in rows):
        raise ValueError("Route changed after generation")
    result = summarize(rows)
    for filename, records in zip(FILES, result, strict=True):
        (out / filename).write_bytes(csv_bytes(records))
    freeze(
        out / "receipts.json",
        dict(
            config=read(out / "config.json"),
            scoring=read(out / "scoring.json"),
            responses=digest(out / "responses.json"),
            hashes={
                "protocol.md": digest(STUDY / "protocol.md"),
                **{k: digest(out / k) for k in ("paired.csv", *FILES)},
            },
        ),
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    for records in export(args.export) if args.export else verify():
        print(csv_bytes(records).decode())
