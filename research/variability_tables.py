"""Reconstruct paired metrics and uncertainty from public, non-textual outcomes."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import combinations
import json
import math
from pathlib import Path
import random
import statistics

from .d1_tables import STUDY as DEV, read_rows
from .external_d1_tables import STUDY as EXTERNAL
from .transfer_tables import STUDY as TRANSFER
from .tables import ROOT, STATUSES, aggregate, csv_bytes, percent, sha

STUDY = ROOT / "experiments/2026-12-20-variability"
SIZES = {
    "mimic_iv": (1163, 931, 134),
    "eicu": (1792, 1204, 165),
    "mimic_iii": (1786, 1198, 167),
}
SEED = 20261220
DRAWS = 10000
HIT = "correct_sql"
DECLINE = "correct_abstention"
NO_SQL = {"missed", DECLINE, "invalid"}


def history():
    """R1 labels and family identifiers are fixed by the earlier publications."""

    def rows(study, name):
        return read_rows((study / name).read_bytes())

    result = {}
    dev = [r for r in rows(DEV, "outcomes.csv") if r["dataset"] == "ehrsql"]
    traces = [r for r in rows(DEV, "trace.csv") if r["dataset"] == "ehrsql"]
    for c, d, t in zip(
        *([r for r in dev if r["variant"] == v] for v in ("c3r", "d1")),
        traces,
        strict=True,
    ):
        if c["ordinal"] != d["ordinal"] or d["ordinal"] != t["ordinal"]:
            raise ValueError("Development order")
        result["mimic_iv", d["ordinal"]] = dict(
            answerable=d["answerable"],
            family=t["family"] or "0",
            c3=c["status"],
            d1=d["status"],
            case_c3="",
            case_d1="",
            fallback=0,
            validation=t["status"],
        )
    transfer = [r for r in rows(TRANSFER, "outcomes.csv") if r["variant"] == "c3"]
    for c, d in zip(transfer, rows(EXTERNAL, "outcomes.csv"), strict=True):
        key = d["dataset"], d["ordinal"]
        if key != (c["dataset"], c["ordinal"]) or c["status"] != d["c3"]:
            raise ValueError("External order")
        result[key] = dict(
            answerable=c["answerable"],
            family=c["family"],
            **{k: d[k] for k in ("c3", "d1", "case_c3", "case_d1", "validation")},
            fallback=int(any(v in d["fallback"].split(",") for v in ("c3", "d1"))),
        )
    return result


def cost(row):
    """Historical short-context tariff, calculated in billionths of a dollar."""
    inputs, cached, written, long_write, outputs = (
        int(row[k]) for k in ("input", "cached", "written", "long_write", "output")
    )
    if (
        inputs > 272000
        or min(
            inputs - cached - written, cached, written - long_write, long_write, outputs
        )
        < 0
    ):
        raise ValueError("Invalid token ledger")
    return Decimal(
        100 * (inputs - cached - written)
        + 10 * cached
        + 125 * (written - long_write)
        + 250 * long_write
        + 500 * outputs
    ).scaleb(-9)


def groups(data):
    expected = history()
    records = defaultdict(list)
    for row in read_rows(data):
        key = row["dataset"], row["ordinal"]
        prev = expected[key]
        group = records[key]
        if row["rep"] != str(1 + len(group)) or len(group) >= 3:
            raise ValueError("Missing or repeated generation")
        for name, value in prev.items():
            if (not group or name in ("answerable", "family")) and row[name] != str(
                value
            ):
                raise ValueError(f"R1 or inventory mismatch: {key} {name}")
        answerable = row["answerable"] == "1"
        statuses = [row["c3"], row["d1"]]
        if key[0] != "mimic_iv":
            statuses += [row["case_c3"], row["case_d1"]]
        elif row["case_c3"] or row["case_d1"]:
            raise ValueError("No case sensitivity panel for MIMIC-IV")
        for status in statuses:
            if (
                status not in STATUSES
                or (answerable and status in (DECLINE, "unanswerable_attempt"))
                or (not answerable and status in (HIT, "wrong_result", "missed"))
            ):
                raise ValueError("Impossible label")
        if any(s in NO_SQL for s in statuses) and len(set(statuses)) != 1:
            raise ValueError("Changed refusal")
        if row["validation"] not in (
            "skipped",
            "changed",
            "unchanged",
            "fallback",
            "budget",
        ):
            raise ValueError("Unexpected validation state")
        if row["validation"] != "changed" and (
            row["c3"] != row["d1"] or row["case_c3"] != row["case_d1"]
        ):
            raise ValueError("Unchanged SQL with different scores")
        for col in ("raw_id", "d1_id", "effective_id"):
            seen = {int(r[col]) for r in group}
            i = int(row[col])
            if (i == 0) != (row["d1"] in NO_SQL) or not 0 <= i <= max(seen | {0}) + 1:
                raise ValueError("Bad question-local SQL identifier")
        if (
            row["fallback"] not in ("0", "1")
            or int(row["input"]) <= 0
            or int(row["output"]) < 0
            or any(
                not math.isfinite(float(row[k])) or float(row[k]) < 0
                for k in ("elapsed_s", "usd")
            )
        ):
            raise ValueError("Incomplete accounting")
        if cost(row) != Decimal(row["usd"]):
            raise ValueError("Cost mismatch")
        group.append(row)
    if records.keys() != expected.keys() or any(len(g) != 3 for g in records.values()):
        raise ValueError("Incomplete clinical panel")
    for db, (n, ans, fam) in SIZES.items():
        cases = [records[db, str(i)] for i in range(1, n + 1)]
        labeled = [g for g in cases if g[0]["answerable"] == "1"]
        if len(labeled) != ans or len({g[0]["family"] for g in labeled}) != fam:
            raise ValueError("Split mismatch")
        yield db, cases


def bootstrap(groups, prefix="", draws=DRAWS):
    """Joint family draws for mean EX, paired gain and item instability."""
    grouped = defaultdict(list)
    for group in groups:
        tag = int(group[0]["family"])
        before = sum(r[prefix + "c3"] == HIT for r in group)
        after = sum(r[prefix + "d1"] == HIT for r in group)
        grouped[tag].append((before, after, int(0 < after < len(group))))
    blocks = []
    for tag in sorted(grouped):
        a, b, c = zip(*grouped[tag], strict=True)
        blocks.append((len(a), sum(a), sum(b), sum(c)))

    def stats(sample):
        n, a, b, c = map(sum, zip(*sample, strict=True))
        return 100 * b / (3 * n), 100 * (b - a) / (3 * n), 100 * c / n

    rng = random.Random(SEED)
    samples = [stats(rng.choices(blocks, k=len(blocks))) for _ in range(draws)]
    result = {}
    for name, point, dist in zip(
        ("ex", "gain", "unstable"),
        stats(blocks),
        zip(*samples, strict=True),
        strict=True,
    ):
        q = statistics.quantiles(dist, n=40, method="inclusive")
        result.update(
            {
                name: round(point, 4),
                name + "_lo": round(q[0], 4),
                name + "_hi": round(q[-1], 4),
            }
        )
    return dict(families=len(blocks), seed=SEED, draws=draws, **result)


def changes(cases, first, last, col):
    """Paired switches. An unanswerable case succeeds only on a correct refusal."""
    pairs = [(g[first], g[last]) for g in cases]
    wins = losses = errors = identical = 0
    for a, b in pairs:
        hit = HIT if a["answerable"] == "1" else DECLINE
        before, after = a[col] == hit, b[col] == hit
        wins += after and not before
        losses += before and not after
        if before != after:
            errors += "sql_error" in (a[col], b[col])
            identical += a["effective_id"] == b["effective_id"]
    return dict(
        n=len(cases),
        improved=wins,
        worsened=losses,
        switched=wins + losses,
        switched_pct=percent(wins + losses, len(cases)),
        with_sql_error=errors,
        same_effective=identical,
    )


def distribution(cases, col, hit):
    counts = Counter(sum(r[col] == hit for r in group) for group in cases)
    return dict(
        n=len(cases),
        **{f"success_{k}": counts[k] for k in range(4)},
        unstable=counts[1] + counts[2],
        unstable_pct=percent(counts[1] + counts[2], len(cases)),
    )


def consistency(cases):
    """Compare text, effective SQL and correctness without exporting SQL."""

    def varied(group, key):
        return len({r[key] for r in group}) > 1

    unstable = [g for g in cases if 0 < sum(r["d1"] == HIT for r in g) < 3]
    edits = Counter(sum(r["validation"] == "changed" for r in g) for g in cases)
    gains = Counter(sum(r["c3"] != HIT and r["d1"] == HIT for r in g) for g in cases)
    return dict(
        n=len(cases),
        input_length_varied=sum(varied(g, "input") for g in cases),
        different_raw=sum(varied(g, "raw_id") for g in cases),
        different_d1=sum(varied(g, "d1_id") for g in cases),
        different_effective=sum(varied(g, "effective_id") for g in cases),
        unstable=len(unstable),
        with_error=sum(any(r["d1"] == "sql_error" for r in g) for g in unstable),
        with_refusal=sum(any(r["d1"] == "missed" for r in g) for g in unstable),
        all_executed=sum(
            all(r["d1"] in (HIT, "wrong_result") for r in g) for g in unstable
        ),
        edits_any=len(cases) - edits[0],
        edits_all=edits[3],
        gained_once=gains[1],
        gained_twice=gains[2],
        gained_thrice=gains[3],
    )


def spread(values):
    return dict(
        mean=round(statistics.mean(values), 4),
        sd=round(statistics.stdev(values), 4),
        minimum=round(min(values), 4),
        maximum=round(max(values), 4),
        span=round(max(values) - min(values), 4),
    )


def tables(data):
    metrics, contrasts, variation, stability, pairs, intervals = [], [], [], [], [], []
    consistency_rows = []
    usage = []
    for db, cases in groups(data):
        ans = [g for g in cases if g[0]["answerable"] == "1"]
        unans = [g for g in cases if g[0]["answerable"] == "0"]
        consistency_rows.append(dict(dataset=db, **consistency(ans)))
        for i in range(3):
            batch = [g[i] for g in cases]
            ledger = {
                k: sum(int(r[k]) for r in batch)
                for k in ("input", "output", "cached", "written", "long_write")
            }
            usage.append(
                dict(
                    dataset=db,
                    rep=i + 1,
                    calls=len(batch),
                    **ledger,
                    usd=sum(cost(r) for r in batch),
                )
            )
        for i, j in combinations(range(3), 2):
            for label, cohort in (("answerable", ans), ("unanswerable", unans)):
                pairs.append(
                    dict(
                        dataset=db,
                        subset=label,
                        first=i + 1,
                        last=j + 1,
                        **changes(cohort, i, j, "d1"),
                    )
                )
        modes = [""] if db == "mimic_iv" else ["", "case_"]
        for prefix in modes:
            tag = dict(dataset=db, mode="preserved" if prefix else "primary")
            intervals.append(dict(**tag, **bootstrap(ans, prefix)))
            values = defaultdict(list)
            for variant in ("c3", "d1"):
                col = prefix + variant
                for label, cohort, hit in (
                    ("answerable", ans, HIT),
                    ("unanswerable", unans, DECLINE),
                ):
                    stability.append(
                        dict(
                            **tag,
                            variant=variant,
                            subset=label,
                            **distribution(cohort, col, hit),
                        )
                    )
            for i in range(3):
                sample = [g[i] for g in cases]
                gained = lost = 0
                for r in sample:
                    a, b = r[prefix + "c3"] == HIT, r[prefix + "d1"] == HIT
                    gained += b and not a
                    lost += a and not b
                for variant in ("c3", "d1"):
                    entry = aggregate(
                        [dict(r, status=r[prefix + variant]) for r in sample]
                    )
                    metrics.append(dict(**tag, variant=variant, rep=i + 1, **entry))
                    values[variant + "_ex"].append(
                        100 * entry["correct_sql"] / len(ans)
                    )
                    if variant == "d1" and not prefix:
                        values["decline"].append(
                            100 * entry["correct_abstention"] / len(unans)
                        )
                values["gain"].append(100 * (gained - lost) / len(ans))
                contrasts.append(
                    dict(
                        **tag,
                        rep=i + 1,
                        gained=gained,
                        lost=lost,
                        delta_pp=percent(gained - lost, len(ans)),
                        changed=sum(r["validation"] == "changed" for r in sample),
                        local_failure=sum(
                            r["validation"] in ("fallback", "budget") for r in sample
                        ),
                        case_fallback=sum(int(r["fallback"]) for r in sample),
                    )
                )
            variation.extend(
                dict(**tag, measure=name, **spread(v)) for name, v in values.items()
            )
    return {
        k + ".csv": csv_bytes(v)
        for k, v in dict(
            metrics=metrics,
            paired=contrasts,
            variation=variation,
            stability=stability,
            switches=pairs,
            consistency=consistency_rows,
            usage=usage,
            intervals=intervals,
        ).items()
    }


def verify(study=STUDY):
    info = json.loads((study / "manifest.json").read_text())
    if (
        info["responses"] != 3 * 4741
        or info["model"] != "gpt-6-luna"
        or info["distinct_ids"] != info["responses"]
    ):
        raise ValueError("Invalid generation receipt")
    for name, h in info["files"].items():
        if sha((study / name).read_bytes()) != h:
            raise ValueError(name)
    for name, h in info["sources"].items():
        if sha((ROOT / name).read_bytes()) != h:
            raise ValueError(name)
    computed = tables((study / "outcomes.csv").read_bytes())
    for name, data in computed.items():
        if (study / name).read_bytes() != data:
            raise ValueError("Different " + name)
    print(computed["variation.csv"].decode())
    print(
        "Verified 4,741 clinical questions, three generations and paired family intervals."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, default=STUDY)
    verify(p.parse_args().study)
