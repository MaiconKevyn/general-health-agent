"""Reconstruct RQ1 effects and validation activity using only public outcomes."""

import argparse
from collections import Counter
from statistics import mean

from . import component_ablation as matrix, sample100, variability_tables
from .h1_tables import HITS, EXECUTED, MISSES

EHR = ("ehrsql", "eicu", "mimic_iii")
HEALTH = (*EHR, "sihrd9")


def activity(data):
    history = variability_tables.history()
    for dataset in EHR:
        name = "mimic_iv" if dataset == "ehrsql" else dataset
        rows = [value for (d, _), value in history.items() if d == name]
        sample = [
            rows[i]
            for i in sample100.positions(
                dataset,
                [
                    "answerable" if r["answerable"] == "1" else "unanswerable"
                    for r in rows
                ],
            )
        ]
        raw = "c3r" if dataset == "ehrsql" else "c3"
        for old, r in zip(sample, data[dataset], strict=True):
            if (old["c3"], old["d1"], old["answerable"]) != (
                r[raw],
                r["d1"],
                r["answerable"],
            ):
                raise ValueError("Validation sample mismatch")
        print(dataset, dict(Counter(r["validation"] for r in sample)))
        if dataset != "ehrsql":
            a = [r for r in sample if r["answerable"] == "1"]
            print(
                "case-sensitive",
                len(a),
                "fallback",
                sum(r["fallback"] for r in a),
                dict(Counter((r["case_c3"] in HITS, r["case_d1"] in HITS) for r in a)),
            )


def diagnostics(data):
    for name, rows in data.items():
        for arm in ("a", "b", "c3", "c3r", "d1"):
            if not rows[0][arm]:
                continue
            a = [r[arm] for r in rows if r["answerable"] == "1"]
            yield dict(
                dataset=name,
                variant=arm,
                n=len(a),
                hits=sum(s in HITS for s in a),
                executed=sum(s in EXECUTED for s in a),
                missed=sum(s in MISSES for s in a),
                failed=sum(s not in EXECUTED | MISSES for s in a),
                strict=a.count("exato") if name == "sihrd9" else "",
                correct_refusals=sum(
                    r[arm] in matrix.sources.REFUSAL
                    for r in rows
                    if r["answerable"] == "0"
                )
                if len(a) < 100
                else "",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = matrix.sample()
    activity(data)
    report = matrix.csv_bytes(list(diagnostics(data)))
    if args.write:
        (matrix.STUDY / "rq1.csv").write_bytes(report)
    if report != (matrix.STUDY / "rq1.csv").read_bytes():
        raise ValueError("Stale diagnostics")
    rows = [r for r in matrix.compare(data) if r["family"] == "v2" and r["rq"] == "RQ1"]
    for arm in ("b", "c3", "d1"):
        for group in (HEALTH, EHR, tuple(data)):
            selected = [r for r in rows if r["arm"] == arm and r["dataset"] in group]
            delta = mean(
                100 * (r["gains"] - r["losses"]) / r["answerable"] for r in selected
            )
            print(
                arm,
                len(group),
                f"{delta:+.3f}",
                {
                    k: sum(r[k] or 0 for r in selected)
                    for k in (
                        "hits",
                        "control_hits",
                        "gains",
                        "losses",
                        "refused",
                        "control_refused",
                        "refusal_gains",
                        "refusal_losses",
                    )
                },
            )
    print("SIHRD9", Counter(r["validation"] for r in data["sihrd9"]))
    for arm, control in (("b", "a"), ("c3", "b"), ("d1", "c3")):
        print(
            arm,
            "strict vs",
            control,
            dict(
                Counter(
                    (r[control] == "exato", r[arm] == "exato") for r in data["sihrd9"]
                )
            ),
        )
    for flag in ("0", "1"):
        group = [r for r in data["sihrd9"] if r["candidates"] == flag]
        print(
            "candidates",
            flag,
            dict(Counter((r["a"] in HITS, r["b"] in HITS) for r in group)),
        )


if __name__ == "__main__":
    main()
