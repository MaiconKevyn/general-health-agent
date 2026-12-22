"""Rebuild the persistence supplement from derived categorical outcomes only."""

import argparse
from collections import Counter, defaultdict
import random
from statistics import quantiles

from .audit_tables import (
    RUNS,
    HIT,
    DBS,
    MINI,
    SCENARIOS,
    STUDY as AUDIT,
    checked_labels,
    groups,
    original_pairs,
    rows,
)
from .tables import ROOT, csv_bytes, sha

STUDY = ROOT / "experiments/2026-12-22-persistence"
DRAWS = 10000
SEED = 20261222
DROP = {"missing", "ties"}
CATEGORIES = {
    "ambiguous": (
        "position",
        "tied_value",
        "names",
        "projection",
        "relative",
        "calendar",
        "event_date",
        "simultaneous",
    ),
    "reference": ("extreme", "sequence"),
    "agent": ("comparison", "episode", "admission", "broad", "pairing"),
    "zero_policy": ("zero",),
    "multiplicity": ("multiplicity",),
    "mixed": ("unit",),
}
CATEGORY = {m: k for k, mechanisms in CATEGORIES.items() for m in mechanisms}


def verify_inputs():
    for line in (STUDY / "inputs.sha256").read_text().splitlines():
        h, name = line.split()
        if sha((ROOT / name).read_bytes()) != h:
            raise ValueError("Input drift: " + name)


def indexed(data, fields):
    result = {}
    for row in rows(data):
        key = tuple(row[f] for f in fields)
        if key in result:
            raise ValueError("Duplicate record")
        result[key] = row
    return result


def linked():
    mapping = indexed((STUDY / "families.csv").read_bytes(), ["dataset", "family"])
    families = {
        (db, q[0]["ordinal"]): q[0]["family"]
        for db, qs in groups((RUNS / "outcomes.csv").read_bytes())
        for q in qs
        if q[0]["answerable"] == "1"
    }
    if mapping.keys() != {(k[0], f) for k, f in families.items()}:
        raise ValueError("Family mismatch")
    ids = {k: int(mapping[k[0], f]["template"]) for k, f in families.items()}
    if set(ids.values()) != set(range(1, 191)):
        raise ValueError("Wrong template universe")
    dev = {t for (d, _), t in ids.items() if d == "mimic_iv"}
    for r in rows((ROOT / "experiments/2026-12-19-transfer/outcomes.csv").read_bytes()):
        if r["variant"] == "a" and r["answerable"] == "1":
            if (ids[r["dataset"], r["ordinal"]] in dev) != (r["shared"] == "1"):
                raise ValueError("Overlap mismatch")
    return ids


def cohorts():
    r1 = dict(original_pairs())
    panel = {
        (d, q[0]["ordinal"]): q
        for d, qs in groups((RUNS / "outcomes.csv").read_bytes())
        for q in qs
    }
    rep = {k for k in r1 if all(a["d1"] == HIT for a in panel[k])}
    mini = {
        (r["dataset"], r["ordinal"])
        for r in rows((MINI / "outcomes.csv").read_bytes())
        if r["dataset"] in DBS and r["d1"] == HIT
    }
    expected = {(k, a) for k in rep for a in ("r2", "r3")} | {(k, "mini") for k in mini}
    results = checked_labels((AUDIT / "labels.csv").read_bytes(), expected)
    triples = {k: (r1[k], results[k, "r2"][1], results[k, "r3"][1]) for k in rep}
    if any(None in t for t in triples.values()):
        raise ValueError("Incomplete three-run control")
    common = {k: set.intersection(*t) for k, t in triples.items()}
    four = {
        k: common[k] & results[k, "mini"][1]
        for k in rep & mini
        if results[k, "mini"][1] is not None
    }
    return r1, triples, common, four, panel


def make_cases(common, four, panel):
    review = indexed((STUDY / "review.csv").read_bytes(), ["dataset", "ordinal"])
    probes = indexed(
        (STUDY / "probes.csv").read_bytes(), ["dataset", "ordinal", "scenario"]
    )
    if review.keys() != {k for k, v in common.items() if v} or probes.keys() != {
        (*k, s) for k, v in common.items() for s in v
    }:
        raise ValueError("Mismatch between strict witnesses and review")
    positions = indexed(
        (STUDY / "positions.csv").read_bytes(), ["dataset", "ordinal", "scenario"]
    )
    expected = {
        (*k, s)
        for k, r in review.items()
        if r["mechanism"] == "position"
        for s in {"original", *common[k]}
    }
    if positions.keys() != expected:
        raise ValueError("Incomplete position trial")
    for (d, _, scene), trial in positions.items():
        fields = ["tie", "rank"]
        if d != "eicu":
            fields.extend(["filtered", "filtered_tie", "filtered_rank"])
        if any(trial[f] not in ("0", "1", "2", "3") for f in fields):
            raise ValueError("Invalid trial count")
        if scene == "original" and any(trial[f] != "3" for f in fields):
            raise ValueError("Position trial changed control")
    cases = []
    for key, r in review.items():
        scenes = [s for s in SCENARIOS if s in common[key]]
        tests = [probes[*key, s] for s in scenes]
        for test in tests:
            if test["checks_met"] != ("" if test["probe"] == "mixed_subset" else "3"):
                raise ValueError("Incomplete diagnostic")
            for arm in ("r1", "r2", "r3"):
                if test["ref_changed"] == test[arm + "_changed"] == "0":
                    raise ValueError("Disagreement without change")
        cases.append(
            dict(
                **r,
                category=CATEGORY[r["mechanism"]],
                scenarios=" ".join(scenes),
                probes=" ".join(t["probe"] for t in tests),
                distinct_texts=len({a["effective_id"] for a in panel[key]}),
                all_pred_equal=int(all(t["same_predictions"] == "1" for t in tests)),
                mini_common=int(bool(four[key])) if key in four else "",
                retained=int(bool(common[key] - DROP)),
            )
        )
    return cases


def bootstrap(pop, events, tags, draws=DRAWS):
    """Sample global templates jointly, preserve the weight of each original schema."""
    blocks = defaultdict(Counter)
    for k in pop:
        blocks[tags[k]][k[0], int(k in events)] += 1
    sizes = Counter(k[0] for k in pop)
    data = [
        tuple(b[d, h] for d in DBS for h in (0, 1)) for _, b in sorted(blocks.items())
    ]
    rng = random.Random(SEED)
    estimates = []
    for _ in range(draws):
        counts = list(map(sum, zip(*rng.choices(data, k=len(data)), strict=True)))
        value = sum(
            sizes[d] * counts[i + 1] / (counts[i] + counts[i + 1])
            for d, i in zip(DBS, (0, 2, 4), strict=True)
        )
        estimates.append(100 * value / len(pop))
    cuts = quantiles(estimates, n=40, method="inclusive")
    return cuts[0], cuts[-1]


def gap_intervals(r1, repeated, tags):
    """Unlike a rate in a fixed subgroup, restore original eligible sizes before forming ratios."""
    blocks = defaultdict(Counter)
    sizes = Counter(k[0] for k in r1)
    for k, strict in r1.items():
        block = blocks[tags[k]]
        block[k[0], 0] += 1
        if strict:
            block[k[0], 1 if k in repeated else 2] += 1
    data = [
        tuple(b[d, h] for d in DBS for h in range(3)) for _, b in sorted(blocks.items())
    ]
    rng = random.Random(SEED)
    values = []
    for _ in range(DRAWS):
        counts = list(map(sum, zip(*rng.choices(data, k=len(data)), strict=True)))
        a, b = [
            sum(
                sizes[d] * counts[i + j] / counts[i]
                for d, i in zip(DBS, (0, 3, 6), strict=True)
            )
            for j in (1, 2)
        ]
        values.append(100 * a / (a + b))
    ci = quantiles(values, n=40, method="inclusive")
    return ci[0], ci[-1]


def build():
    verify_inputs()
    tags = linked()
    r1, triples, common, four, panel = cohorts()
    cases = make_cases(common, four, panel)
    summary = []
    for cat in CATEGORIES:
        for code in ("all", *CATEGORIES[cat]):
            subset = [
                r
                for r in cases
                if r["category"] == cat and (code == "all" or r["mechanism"] == code)
            ]
            counts = Counter(r["dataset"] for r in subset)
            summary.append(
                dict(
                    category=cat,
                    mechanism=code,
                    **{db: counts[db] for db in DBS},
                    n=len(subset),
                    retained=sum(r["retained"] for r in subset),
                    mini_eligible=sum(r["mini_common"] != "" for r in subset),
                    mini_shared=sum(r["mini_common"] == 1 for r in subset),
                )
            )
    sensitivity = []
    for db in (*DBS, "all"):
        keys = [k for k in triples if db == "all" or k[0] == db]
        for mode, drop in (
            ("strict", set()),
            ("no_missing", {"missing"}),
            ("no_ties", {"ties"}),
            ("neither", DROP),
            ("dates", set(SCENARIOS) - {"day1", "day30", "day365"}),
        ):
            sets = [[s - drop for s in triples[k]] for k in keys]
            sensitivity.append(
                dict(
                    dataset=db,
                    filter=mode,
                    n=len(keys),
                    r1=sum(bool(x[0]) for x in sets),
                    any_run=sum(any(x) for x in sets),
                    all_runs=sum(all(x) for x in sets),
                    common=sum(bool(common[k] - drop) for k in keys),
                    mini_eligible=sum(k in four for k in keys),
                    four=sum(bool(four.get(k, set()) - drop) for k in keys),
                )
            )
    intervals = []
    for metric, pop, hits in (
        ("persistent", common, {k for k, v in common.items() if v}),
        ("neither", common, {k for k, v in common.items() if v - DROP}),
        ("four", four, {k for k, v in four.items() if v}),
        ("missed_r1", {k for k, v in r1.items() if v}, {k for k in common if r1[k]}),
    ):
        low, high = (
            gap_intervals(r1, common, tags)
            if metric == "missed_r1"
            else bootstrap(pop, hits, tags)
        )
        counts = Counter(tags[k] for k in hits)
        intervals.append(
            dict(
                metric=metric,
                n=len(pop),
                events=len(hits),
                pct=round(100 * len(hits) / len(pop), 4),
                low=round(low, 4),
                high=round(high, 4),
                templates=len(
                    {tags[k] for k in (r1 if metric == "missed_r1" else pop)}
                ),
                event_templates=len(counts),
                top5=sum(v for _, v in counts.most_common(5)),
            )
        )
    return {
        name + ".csv": csv_bytes(records)
        for name, records in dict(
            cases=cases, summary=summary, sensitivity=sensitivity, intervals=intervals
        ).items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create new tables only")
    args = parser.parse_args()
    for name, data in build().items():
        path = STUDY / name
        if args.write:
            with path.open("xb") as f:
                f.write(data)
        if data != path.read_bytes():
            raise ValueError("Changed table: " + name)
        print("OK", name)


if __name__ == "__main__":
    main()
