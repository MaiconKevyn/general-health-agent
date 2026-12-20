"""Recompute the robustness tables offline from outcome labels only."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .semantic_tables import DBS, STUDY as PREVIOUS, rows, verify as verify_semantic
from .tables import ROOT, csv_bytes, sha

STUDY = ROOT / "experiments/2026-12-20-robustness"
SCENARIOS = (
    "day1",
    "day30",
    "day365",
    "upper",
    "missing",
    "ties",
    "duplicate",
    "episode",
)
DETAILS = (
    "flip_0_1",
    "flip_1_0",
    "ref_absent",
    "pred_absent",
    "empty_null",
    "null_count",
    "numeric_close",
    "other",
)
VALID = {"same", "normalized", "different", "format"}
STATES = VALID | {"failure", "unstable"}


def group_cases(data):
    expected = {
        r["case"]: r
        for r in rows((PREVIOUS / "cases.csv").read_bytes())
        if r["status"] == "correct_sql"
    }
    grouped = defaultdict(dict)
    for r in rows(data):
        k = r["case"]
        s = r["scenario"]
        status = r["state"]
        if (
            k not in expected
            or r["dataset"] != expected[k]["dataset"]
            or s not in SCENARIOS
            or s in grouped[k]
        ):
            raise ValueError("Unpaired rows")
        if r["control"] not in {"stable", "failure", "drift"} or status not in STATES:
            raise ValueError("Unexpected state")
        if (status == "different" and r["detail"] not in DETAILS) or (
            status != "different" and r["detail"]
        ):
            raise ValueError("Invalid discrepancy")
        if status != "failure":
            if not all(r[x] in {"0", "1"} for x in ("changed_ref", "changed_pred")):
                raise ValueError("Invalid exposure")
            if (
                r["detail"].startswith("flip")
                and [r["gold_shape"], r["pred_shape"]] != r["detail"].split("_")[1:]
            ):
                raise ValueError("Inconsistent flip")
        grouped[k][s] = r
    if expected.keys() != grouped.keys():
        raise ValueError("Missing cases")
    for k, group in grouped.items():
        if (
            set(group) != set(SCENARIOS)
            or len({r["control"] for r in group.values()}) != 1
        ):
            raise ValueError("Incomplete case")
        base = expected[k]
        base["control"] = group["day1"]["control"]
        base["eligible"] = base["control"] == "stable" and base["full"] == "1"
        if base["eligible"]:
            for r in group.values():
                if r["state"] == "different" and not changed(r):
                    raise ValueError("Disagreement without change")
    return expected, grouped


def changed(r):
    return r["changed_ref"] == "1" or r["changed_pred"] == "1"


def direction(records):
    counts = Counter(
        (r["changed_ref"], r["changed_pred"])
        for r in records
        if r["state"] == "different"
    )
    return dict(
        ref_only=counts["1", "0"],
        pred_only=counts["0", "1"],
        both_changed=counts["1", "1"],
    )


def sensitivity(db, eligible, by_case):
    panels = {
        "all": SCENARIOS,
        "without_upper": tuple(s for s in SCENARIOS if s != "upper"),
        "dates": ("day1", "day30", "day365"),
        "observations": ("missing", "ties", "duplicate", "episode"),
    }
    for label, scenes in panels.items():
        ids = set()
        material = set()
        flipped = set()
        touched = set()
        valid = set()
        for k in eligible:
            results = [by_case[k][s] for s in scenes]
            if all(r["state"] in VALID for r in results):
                valid.add(k)
            for r in results:
                if r["state"] in VALID and changed(r):
                    touched.add(k)
                if r["state"] != "different":
                    continue
                ids.add(k)
                if r["detail"] not in {"empty_null", "numeric_close"}:
                    material.add(k)
                if r["detail"].startswith("flip"):
                    flipped.add(k)
        yield dict(
            dataset=db,
            panel=label,
            n=len(eligible),
            complete=len(valid),
            changed=len(touched),
            witnesses=len(ids),
            complete_witnesses=len(ids & valid),
            excluding_empty_null_and_close=len(material),
            flips=len(flipped),
        )


def summarize(group):
    states = Counter(r["state"] for r in group)
    details = Counter(r["detail"] for r in group if r["state"] == "different")
    return dict(
        tested=len(group),
        valid=sum(states[v] for v in VALID),
        changed=sum(changed(r) and r["state"] in VALID for r in group),
        **{k: states[k] for k in sorted(STATES)},
        **{k: details[k] for k in DETAILS},
    )


def associations(eligible, by_case, features):
    out = []
    for k in eligible:
        f = features[k]
        case_delta = f["gold_case_ops"] == "0" and f["sql_case_ops"] == "1"
        order_delta = f["gold_order_limit"] == "1" and f["sql_extreme"] == "1"
        r = by_case[k]["upper"]
        empty = any(r["detail"] == "empty_null" for r in by_case[k].values())
        out.append((r["state"] == "different", case_delta, empty, order_delta))
    return dict(
        case_ops=sum(b for a, b, c, d in out),
        case_ops_witnesses=sum(a and b for a, b, c, d in out),
        empty_null=sum(c for a, b, c, d in out),
        order_extreme=sum(d for a, b, c, d in out),
        empty_order_extreme=sum(c and d for a, b, c, d in out),
    )


def tables(data, raw_features):
    cases, by_case = group_cases(data)
    features = {r["case"]: r for r in rows(raw_features)}
    if cases.keys() != features.keys() or len(features) != len(rows(raw_features)):
        raise ValueError("Missing or repeated SQL features")
    scenarios = []
    secondary = []
    summaries = []
    overlaps = []
    for db in (*DBS, "all"):
        ids = [k for k, b in cases.items() if db == "all" or b["dataset"] == db]
        eligible = {k for k in ids if cases[k]["eligible"]}
        prior = {k for k in ids if cases[k]["test"] == "witness"}
        prior_sample = {
            k
            for k in ids
            if set(cases[k]["strata"].split()) & {"boolean_hit", "time_hit"}
        }
        boolean = {k for k in eligible if "boolean_hit" in cases[k]["strata"].split()}
        secondary.extend(sensitivity(db, eligible, by_case))
        affected = set()
        for scene in SCENARIOS:
            pool = [by_case[k][scene] for k in eligible]
            scenarios.append(
                dict(dataset=db, scenario=scene, **summarize(pool), **direction(pool))
            )
            affected.update(
                k
                for k in eligible
                if changed(by_case[k][scene]) and by_case[k][scene]["state"] in VALID
            )
        hits = {
            s: {k for k in eligible if by_case[k][s]["state"] == "different"}
            for s in SCENARIOS
        }
        found = set().union(*hits.values())
        complete = {
            k for k in eligible if all(r["state"] in VALID for r in by_case[k].values())
        }
        strict = {
            k
            for k in eligible
            if all(r["state"] == "same" for r in by_case[k].values())
        }
        details = {
            k: {r["detail"] for r in by_case[k].values() if r["state"] == "different"}
            for k in found
        }
        original_shifts = hits["day30"] | hits["day365"]
        for s, group in hits.items():
            rest = set().union(*(others for t, others in hits.items() if t != s))
            overlaps.append(
                dict(
                    dataset=db,
                    scenario=s,
                    unique=len(group - rest),
                    shared=len(group & rest),
                )
            )
        summaries.append(
            dict(
                dataset=db,
                original=len(ids),
                **associations(eligible, by_case, features),
                control_failure=sum(cases[k]["control"] != "stable" for k in ids),
                normalization_only=sum(
                    cases[k]["control"] == "stable" and cases[k]["full"] == "0"
                    for k in ids
                ),
                eligible=len(eligible),
                changed=len(affected),
                witnesses=len(found),
                all_same=len(strict),
                inconclusive=len(eligible - found - strict),
                complete=len(complete),
                complete_witnesses=len(found & complete),
                prior_sample=len(prior_sample),
                prior=len(prior),
                recovered=len(prior & original_shifts),
                old_shifts=len(original_shifts),
                extra_scenarios=len(found - original_shifts),
                outside_sample=len(found - prior_sample),
                boolean=len(boolean),
                boolean_witnesses=len(boolean & found),
                boolean_flips=sum(
                    k in boolean and any(x.startswith("flip") for x in d)
                    for k, d in details.items()
                ),
                only_empty_null=sum(d == {"empty_null"} for d in details.values()),
                only_numeric_close=sum(
                    d == {"numeric_close"} for d in details.values()
                ),
                beyond_empty_null_or_close=sum(
                    bool(d - {"empty_null", "numeric_close"}) for d in details.values()
                ),
                multiple=sum(sum(k in v for v in hits.values()) > 1 for k in found),
            )
        )
    return {
        "summary.csv": csv_bytes(summaries),
        "sensitivity.csv": csv_bytes(secondary),
        "scenarios.csv": csv_bytes(scenarios),
        "overlap.csv": csv_bytes(overlaps),
    }


def verify(study=STUDY):
    verify_semantic()
    manifest = json.loads((study / "manifest.json").read_text())
    if manifest["source"] != sha((PREVIOUS / "manifest.json").read_bytes()):
        raise ValueError("Source drift")
    for name, h in manifest["files"].items():
        if sha((study / name).read_bytes()) != h:
            raise ValueError("Modified file: " + name)
    for name, data in tables(
        (study / "pairs.csv").read_bytes(), (study / "features.csv").read_bytes()
    ).items():
        if data != (study / name).read_bytes():
            raise ValueError("Modified summary: " + name)
    print(
        "Verified original matches, eight scenarios and deduplicated counterexamples."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, default=STUDY)
    verify(p.parse_args().study)
