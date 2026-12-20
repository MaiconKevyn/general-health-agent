"""Rebuild the clinical semantic review without SQL, patient data, SDK or network."""

import argparse
from collections import Counter
import csv
import io
import json
from pathlib import Path

from .tables import ROOT, csv_bytes, sha

STUDY = ROOT / "experiments/2026-12-19-semantic"
DBS = {
    "mimic_iv": ("v", 1163, 931),
    "eicu": ("e", 1792, 1204),
    "mimic_iii": ("m", 1786, 1198),
}


def rows(data, delimiter=","):
    return list(csv.DictReader(io.StringIO(data.decode()), delimiter=delimiter))


def outcome(r):
    if r["kind"] not in ("existence", "boolean") or r["gold_shape"] not in ("0", "1"):
        return ""
    if r["replay"] != "stable" or r["pred_shape"] not in ("0", "1"):
        return "other"
    return {"11": "tp", "00": "tn", "01": "fp", "10": "fn"}[
        r["gold_shape"] + r["pred_shape"]
    ]


def counts(data):
    tally = Counter(map(outcome, data))
    return dict(
        n=len(data),
        positive=sum(r["gold_shape"] == "1" for r in data),
        **{k: tally[k] for k in ("tp", "fn", "tn", "fp", "other")},
        missed=sum(r["status"] == "missed" for r in data),
        errors=sum(r["status"] == "sql_error" for r in data),
        null_predictions=sum(r["pred_shape"] == "null" for r in data),
    )


def tables(data, notes, gains):
    cases = rows(data)
    review = rows(notes, "\t")
    gain_rows = rows(gains, "\t")
    by_case = {r["case"]: r for r in review}
    selected = {
        r["case"]
        for r in cases
        if set(r["strata"].split()) & {"fn", "fp", "time_error", "loss"}
        or r["test"] == "witness"
    }
    if (
        len(cases) != sum(n for _, n, _ in DBS.values())
        or len(review) != len(by_case)
        or set(by_case) != selected
    ):
        raise ValueError("Unexpected or missing review")
    if {r["case"] for r in cases if "gain" in r["strata"].split()} != {
        g["case"] for g in gain_rows
    } or len(gain_rows) != 15:
        raise ValueError("Wrong gain sample")
    boolean, tests, coverage, mechanisms = [], [], [], []
    for db, (letter, n, ans) in DBS.items():
        group = [r for r in cases if r["dataset"] == db]
        if [r["case"] for r in group] != [
            letter + str(i) for i in range(1, n + 1)
        ] or sum(r["kind"] != "unsupported" for r in group) != ans:
            raise ValueError("Unexpected split")
        for r in group:
            flags = r["strata"].split()
            value = outcome(r)
            if any((k in flags) != (value == k) for k in ("fn", "fp")) or (
                "boolean_hit" in flags
            ) != (value in ("tn", "tp")):
                raise ValueError("Inconsistent orientation")
            if (r["test"] == "witness") != bool(
                {r["minus30"], r["minus365"]} & {"flip", "different"}
            ):
                raise ValueError("Unreviewed counterexample")
        stable = [r for r in group if r["replay"] == "stable"]
        wrong = [r for r in stable if r["status"] == "wrong_result"]
        meaningful = [r for r in wrong if r["gold_shape"] not in ("empty", "null")]
        coverage.append(
            dict(
                dataset=db,
                n=n,
                answerable=ans,
                stable=len(stable),
                failures=sum(r["replay"] == "failure" for r in group),
                drift=sum(r["replay"] == "drift" for r in group),
                missed=sum(r["status"] == "missed" for r in group),
                false_attempts=sum(
                    r["kind"] == "unsupported" and r["status"] != "correct_abstention"
                    for r in group
                ),
                wrong_stable=len(wrong),
                informative_reference=len(meaningful),
                empty=sum(r["pred_shape"] == "empty" for r in meaningful),
                null=sum(r["pred_shape"] == "null" for r in meaningful),
            )
        )
        for subset in ("all", "existence"):
            pool = [
                r
                for r in group
                if outcome(r) and (subset == "all" or r["kind"] == subset)
            ]
            boolean.append(dict(dataset=db, subset=subset, **counts(pool)))
        for tag in ("fn", "fp", "time_error"):
            pool = [r for r in group if tag in r["strata"].split()]
            categories = Counter(by_case[r["case"]]["group"] for r in pool)
            for category, k in sorted(categories.items()):
                mechanisms.append(dict(dataset=db, stratum=tag, category=category, n=k))
            if tag == "time_error" and len(pool) != 12:
                raise ValueError("Incomplete error sample")
        for tag in ("boolean_hit", "time_hit"):
            pool = [r for r in group if tag in r["strata"].split()]
            if tag == "time_hit" and len(pool) != 12:
                raise ValueError("Incomplete time sample")
            results = [{r["minus30"], r["minus365"]} for r in pool]
            tests.append(
                dict(
                    dataset=db,
                    stratum=tag,
                    n=len(pool),
                    both_valid=sum("failure" not in x and "" not in x for x in results),
                    witnesses=sum(bool(x & {"flip", "different"}) for x in results),
                    flips=sum("flip" in x for x in results),
                    neg_to_pos=sum("0->1" in (r["dir30"], r["dir365"]) for r in pool),
                    pos_to_neg=sum("1->0" in (r["dir30"], r["dir365"]) for r in pool),
                )
            )
    return {
        name + ".csv": csv_bytes(tab)
        for name, tab in (
            ("boolean", boolean),
            ("probes", tests),
            ("coverage", coverage),
            ("mechanisms", mechanisms),
        )
    }


def verify(study=STUDY):
    manifest = json.loads((study / "manifest.json").read_text())
    files = {name: (study / name).read_bytes() for name in manifest["files"]}
    if any(sha(content) != manifest["files"][name] for name, content in files.items()):
        raise ValueError("Modified review")
    for name, value in tables(
        files["cases.csv"], files["review.tsv"], files["gains.tsv"]
    ).items():
        if files[name] != value:
            raise ValueError(name)
    print("Verified semantic review, denominators, paired probes and case annotations.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=STUDY)
    verify(parser.parse_args().study)
