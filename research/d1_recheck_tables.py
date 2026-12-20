"""Rebuild field-level counts for the external D.1 follow-up, offline."""

import argparse
from collections import defaultdict
from pathlib import Path

from .external_d1_tables import STUDY, baseline, verify
from .d1_tables import read_rows
from .tables import ROOT, csv_bytes

CHECK = ROOT / "experiments/2026-12-19-d1-recheck"


def read(path):
    return read_rows(path.read_bytes())


def key(row):
    return row["dataset"], row["ordinal"]


def transition(a, b):
    if a == "correct_sql":
        return "kept" if b == a else "lost"
    return "gained" if b == "correct_sql" else "still_wrong"


def summarize(folder):
    original = read(STUDY / "outcomes.csv")
    repeated = read(folder / "reproduced/outcomes.csv")
    edits = read(folder / "edits.csv")
    changed = {}
    for old, new, src in zip(original, repeated, baseline(), strict=True):
        for k in old:
            if (
                k
                not in (
                    "ms",
                    "nocase",
                    "case_nocase",
                    "nocase_full",
                    "case_nocase_full",
                    "case_c3",
                    "case_c3_full",
                    "case_d1",
                    "case_d1_full",
                )
                and old[k] != new[k]
            ):
                raise ValueError(f"Changed input or primary outcome: {k}")
        if key(old) != key(src) or new["d1_id"] != "0":
            raise ValueError("Unpaired or nonidentical normalized statement")
        if int(old["replaced"]):
            changed[key(old)] = old, src
    if [key(x) for x in edits] != list(changed):
        raise ValueError("Incomplete or misordered edits")
    counts = defaultdict(
        lambda: dict(
            edited=0,
            literals=0,
            masked=0,
            unanswerable=0,
            gained=0,
            lost=0,
            kept=0,
            still_wrong=0,
            empty=0,
            null_only=0,
            scalar_zero=0,
            other=0,
            error=0,
            replay_gained=0,
            replay_lost=0,
        )
    )
    for row in edits:
        old, src = changed[key(row)]
        if (
            row["edits"] != old["replaced"]
            or row["answerable"] != src["answerable"]
            or int(row["masked"]) != (old["case_d1_id"] == old["case_c3_id"])
        ):
            raise ValueError("Invalid changed case")
        count = counts[row["dataset"], row["fields"]]
        count["edited"] += 1
        count["literals"] += int(row["edits"])
        if row["masked"] == "1":
            count["masked"] += 1
        elif row["answerable"] == "0":
            count["unanswerable"] += 1
        else:
            pair = transition(old["case_c3"], old["case_d1"])
            count[pair] += 1
            replay = transition(row["before"], row["after"])
            if replay in ("gained", "lost"):
                count["replay_" + replay] += 1
            if pair == "gained":
                count[row["before_shape"]] += 1
    return csv_bytes(
        [
            dict(dataset=d, fields=f, **values)
            for (d, f), values in sorted(counts.items())
        ]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=CHECK)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    verify()
    verify(args.study / "reproduced")
    data = summarize(args.study)
    out = args.study / "fields.csv"
    if args.export:
        with out.open("xb") as f:
            f.write(data)
    if out.read_bytes() != data:
        raise ValueError("Field counts differ")
    print("Verified original and repeated outcomes and edited fields.")
