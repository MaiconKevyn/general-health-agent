"""Rebuild five paired comparisons from public ordinal outcomes, without the SDK."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
import math
from pathlib import Path
import random
import statistics

from .d1_tables import read_rows
from .tables import ROOT, STATUSES, csv_bytes, sha
from . import variability_tables as vg

STUDY = ROOT / "experiments/2026-12-20-mini"
SIZES = {
    "spider": (1034, 1034),
    "bird": (500, 500),
    **{k: v[:2] for k, v in vg.SIZES.items()},
}
SEED = 20261221


def luna():
    single = defaultdict(dict)
    for row in read_rows((vg.DEV / "outcomes.csv").read_bytes()):
        d = row["dataset"]
        if d in ("spider", "bird") and row["variant"] in ("c3r", "d1"):
            k = "c3" if row["variant"] == "c3r" else "d1"
            r = single[d, row["ordinal"]]
            r[k] = row["status"]
            r.update(
                usd=row["usd"], elapsed_s=row["elapsed_s"], answerable=row["answerable"]
            )
    result = {k: [v] for k, v in single.items()}
    for db, items in vg.groups((vg.STUDY / "outcomes.csv").read_bytes()):
        for group in items:
            result[db, group[0]["ordinal"]] = group
    return result


def validate(r, ref):
    if r["answerable"] != ref["answerable"]:
        raise ValueError("Label mismatch")
    ext = r["dataset"] in ("eicu", "mimic_iii")
    labels = [r[k] for k in ("c3", "d1", "nocase", "case_c3", "case_d1", "case_nocase")]
    if not ext:
        if any(labels[3:]):
            raise ValueError("Unexpected scorer")
        labels = labels[:3]
    for status in labels:
        if status not in STATUSES or (status in vg.NO_SQL and len(set(labels)) != 1):
            raise ValueError("Bad status or changed refusal")
        if status in (
            ("correct_abstention", "unanswerable_attempt")
            if r["answerable"] == "1"
            else ("correct_sql", "wrong_result", "missed")
        ):
            raise ValueError("Impossible status")
    if (r["validation"] == "changed") != (int(r["replaced"]) > 0) or int(
        r["checks"]
    ) < int(r["replaced"]) + int(r["ambiguous"]):
        raise ValueError("Inconsistent edits")
    if r["validation"] not in {"changed", "unchanged", "skipped", "budget", "fallback"}:
        raise ValueError("Bad validation state")
    for count, field in (
        ("replaced", "edited_fields"),
        ("ambiguous", "ambiguous_fields"),
    ):
        if bool(int(r[count])) != bool(r.get(field)):
            raise ValueError("Missing or extraneous field summary")
    if r["validation"] != "changed" and (
        r["c3"] != r["d1"] or r["case_c3"] != r["case_d1"]
    ):
        raise ValueError("Unchanged SQL")
    i, c, o = map(int, (r["input"], r["cached"], r["output"]))
    if min(i - c, c, o) < 0 or Decimal(r["usd"]) != Decimal(
        750 * (i - c) + 75 * c + 4500 * o
    ).scaleb(-9):
        raise ValueError("Bad cost")


def interval(pairs, prefix, draws=10000):
    blocks = defaultdict(lambda: [0, 0, 0])

    def gain(r):
        return int(r[prefix + "d1"] == vg.HIT) - int(r[prefix + "c3"] == vg.HIT)

    for r, old in pairs:
        if r["answerable"] == "1":
            b = blocks[old[0]["family"]]
            b[0] += 1
            b[1] += gain(r)
            b[2] += sum(map(gain, old))

    def stats(sample):
        n, a, b = map(sum, zip(*sample, strict=True))
        return 100 * a / n, 100 * b / (3 * n), 100 * (3 * a - b) / (3 * n)

    data = [blocks[k] for k in sorted(blocks)]
    rng = random.Random(SEED)
    dist = [stats(rng.choices(data, k=len(data))) for _ in range(draws)]
    row = dict(families=len(data), seed=SEED, draws=draws)
    for name, val, values in zip(
        ("mini", "luna_mean", "difference"),
        stats(data),
        zip(*dist, strict=True),
        strict=True,
    ):
        q = statistics.quantiles(values, n=40, method="inclusive")
        row.update(
            {
                name: round(val, 4),
                name + "_lo": round(q[0], 4),
                name + "_hi": round(q[-1], 4),
            }
        )
    return row


def compare(before, after):
    gained = sum(
        a != vg.HIT and b == vg.HIT for a, b in zip(before, after, strict=True)
    )
    lost = sum(a == vg.HIT and b != vg.HIT for a, b in zip(before, after, strict=True))
    return dict(
        before=before.count(vg.HIT),
        after=after.count(vg.HIT),
        gained=gained,
        lost=lost,
        delta_pp=round(100 * (gained - lost) / len(before), 4),
    )


def tables(data):
    ref = luna()
    groups = defaultdict(list)
    for r in read_rows(data):
        db = r["dataset"]
        if r["ordinal"] != str(len(groups[db]) + 1):
            raise ValueError("Unexpected order")
        old = ref[db, r["ordinal"]]
        validate(r, old[0])
        groups[db].append((r, old))
    if set(groups) != set(SIZES):
        raise ValueError("Unexpected sets")
    metrics, changes, intervals, ledger = [], [], [], []
    transitions = []
    for db, (n, ans) in SIZES.items():
        pairs = groups[db]
        if len(pairs) != n or sum(r["answerable"] == "1" for r, _ in pairs) != ans:
            raise ValueError("Incomplete set")
        rows = [r for r, _ in pairs]
        counts = Counter((r["answerable"], g[0]["d1"], r["d1"]) for r, g in pairs)
        for (answerable, before, after), count in sorted(counts.items()):
            transitions.append(
                dict(
                    dataset=db,
                    answerable=answerable,
                    luna_d1=before,
                    mini_d1=after,
                    n=count,
                )
            )
        times = sorted(float(r["elapsed_s"]) for r in rows)
        ledger.append(
            dict(
                dataset=db,
                calls=n,
                **{
                    k: sum(int(r[k]) for r in rows)
                    for k in ("input", "cached", "output")
                },
                usd=sum(Decimal(r["usd"]) for r in rows),
                luna_r1_usd=sum(Decimal(g[0]["usd"]) for _, g in pairs).quantize(
                    Decimal("0.000000001")
                ),
                p50_s=statistics.median(times),
                p95_s=times[math.ceil(0.95 * n) - 1],
                checked=sum(int(r["checks"]) > 0 for r in rows),
                changed=sum(r["validation"] == "changed" for r in rows),
                ambiguous=sum(int(r["ambiguous"]) for r in rows),
                local_failure=sum(
                    r["validation"] in ("budget", "fallback") for r in rows
                ),
                fallback=sum(int(r["fallback"]) for r in rows),
            )
        )
        for mode, prefix in (
            [("primary", ""), ("preserved", "case_")]
            if db in ("eicu", "mimic_iii")
            else [("primary", "")]
        ):
            ids = dict(dataset=db, mode=mode)
            if db in vg.SIZES:
                intervals.append(dict(**ids, **interval(pairs, prefix)))
            labels = {}
            for key, source, variant in (
                ("luna_c3", 1, "c3"),
                ("luna_d1", 1, "d1"),
                ("mini_c3", 0, "c3"),
                ("mini_d1", 0, "d1"),
                ("mini_nocase", 0, "nocase"),
            ):
                states = [(g[0] if source else r)[prefix + variant] for r, g in pairs]
                cnt = Counter(states)
                labels[key] = [
                    s
                    for s, r in zip(states, rows, strict=True)
                    if r["answerable"] == "1"
                ]
                metrics.append(
                    dict(
                        **ids,
                        variant=key,
                        n=n,
                        answerable=ans,
                        ex=round(100 * cnt[vg.HIT] / ans, 4),
                        coverage=round(
                            100 * (n - sum(cnt[k] for k in vg.NO_SQL)) / n, 4
                        ),
                        **{k: cnt[k] for k in STATUSES},
                    )
                )
            for left, right in (
                ("mini_c3", "mini_d1"),
                ("luna_c3", "luna_d1"),
                ("luna_c3", "mini_c3"),
                ("luna_d1", "mini_d1"),
                ("mini_nocase", "mini_d1"),
            ):
                changes.append(
                    dict(
                        **ids,
                        control=left,
                        variant=right,
                        answerable=ans,
                        **compare(labels[left], labels[right]),
                    )
                )
    return {
        name + ".csv": csv_bytes(rows)
        for name, rows in (
            ("metrics", metrics),
            ("paired", changes),
            ("intervals", intervals),
            ("usage", ledger),
            ("transitions", transitions),
        )
    }


def verify(study=STUDY, write=False):
    for line in (STUDY / "preflight.sha256").read_text().splitlines():
        expected, path = line.split(maxsplit=1)
        if (
            path.startswith("experiments/")
            and sha((ROOT / path).read_bytes()) != expected
        ):
            raise ValueError(f"Changed public input {path}")
    data = (study / "outcomes.csv").read_bytes()
    manifest = json.loads((study / "manifest.json").read_bytes())
    if (
        manifest["outcomes"] != sha(data)
        or manifest["scoring"]["script"]
        != sha((ROOT / "research/mini_score.py").read_bytes())
        or manifest["responses"] != 6275
        or manifest["model"] != "gpt-5.4-mini-2026-03-17"
        or manifest["preflight"] != sha((STUDY / "preflight.sha256").read_bytes())
    ):
        raise ValueError("Changed receipt")
    for path, payload in tables(data).items():
        target = study / path
        if write and not target.exists():
            target.write_bytes(payload)
        if target.read_bytes() != payload:
            raise ValueError(path)
    print("Verified 6,275 pairs, five datasets, costs and clinical family intervals.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, default=STUDY)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    verify(a.study, a.write)
