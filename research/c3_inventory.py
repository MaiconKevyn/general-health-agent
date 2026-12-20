"""Aggregate C.3 probes without exporting prompts, SQL, example IDs or values."""

import argparse
import csv
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from healthbench.datasets import load
from healthbench.evaluation import equal, query
from healthbench.prepare import EHR
from healthbench.run import read
from .error_inventory import OK, transition
from .replay import replay
from .tables import COMBINED, COMBINED_STUDY, ROOT, csv_bytes

CONTROLS = tuple(v for v in COMBINED if v != "c3")
TESTS = {
    "spider": "inner cast nocase count_all remove_distinct limit_one first reference_case reference_spaces",
    "bird": "sentinels element nocase first decorrelate",
    "ehrsql": "title nocase first measure metric dedup fold_metric fold_metric_unique",
}
PRIORITY = {
    "spider": "reference_spaces reference_case inner cast nocase count_all remove_distinct",
    "bird": "sentinels element nocase precision",
    "ehrsql": "title nocase metric dedup",
}


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def numbers(text):
    return set(
        re.findall(r"(?<![a-zA-Z0-9.])\d+(?:\.\d+)?(?![a-zA-Z0-9])", text or "")
    ) - {"0", "1", "100"}


def intent(question):
    # Descriptive, chosen after seeing inappropriate attempts. Never use as a gate.
    return bool(
        re.search(
            r"\b(pie chart|cluster|recommended dose|gender (?:limit|restriction|restricted))\b",
            question,
            re.I,
        )
    )


def topic(template):
    t = template.lower()
    for token, name in (
        ("mortality", "mortality"),
        ("[time_filter_within]", "event_window"),
        ("[n_rank]", "other_top"),
        ("cost", "cost"),
        ("percentile", "percentile"),
        ("current patients aged", "current_age"),
        ("date of birth", "birth_date"),
        ("[unit_average]", "interval"),
        ("[time_filter_exact", "time_point"),
    ):
        if token in t:
            return name
    return "other"


def group(dataset, r):
    if r["status"] == "sql_error":
        return r["error"]
    if r["status"] != "wrong_result":
        return r["status"]
    for key in PRIORITY[dataset].split():
        if r.get(key) == "1":
            return key
    if r["projection"]:
        return "projection"
    if r.get("one_of_many") == "1":
        return "one_of_many"
    if r["cp"] != "0" and r["cg"] != "0" and r["cp"] != r["cg"]:
        return "width"
    if r["empty"] == "1":
        return "empty"
    if dataset == "ehrsql" and r["dense"] == "1":
        return "dense"
    return "other"


def summarize(errors):
    groups = []
    for (d, g), n in Counter((r["dataset"], r["group"]) for r in errors).items():
        selected = [r for r in errors if (r["dataset"], r["group"]) == (d, g)]
        groups.append(
            dict(
                dataset=d,
                group=g,
                n=n,
                never=sum(r["never"] for r in selected),
                **{v: sum(r[v] for r in selected) for v in CONTROLS},
            )
        )
    return sorted(groups, key=lambda r: (r["dataset"], -r["n"], r["group"]))


def export(folder, runs):
    from .probes import timeout_probe

    replay(COMBINED_STUDY, runs, None, 4)
    labels = {r["id"]: r["template"] for r in read(EHR / "valid/annotated.json")}
    observations = defaultdict(dict)
    for r in rows(COMBINED_STUDY / "outcomes.csv"):
        observations[r["dataset"], int(r["ordinal"])][r["variant"]] = r
    spelling = iter(rows(folder / "spelling.csv"))
    errors, tests, cohorts = [], [], []
    for dataset in ("ehrsql", "spider", "bird"):
        data = rows(folder / "probes" / f"{dataset}.csv")
        subsets = defaultdict(list)
        for i, (case, r) in enumerate(zip(load(dataset), data, strict=True), 1):
            obs = observations[dataset, i]
            ref = obs["c3"]
            p = next(spelling)
            if (
                r["key"] != case.key
                or p["key"] != case.key
                or p["status"] != r["status"]
                or r["status"] != ref["status"]
                or ref["db"] != case.db.stem
                or p["parse_error"] != "0"
            ):
                raise ValueError(f"Misalignment in {dataset} {i}")
            r["spelling"] = p["spelling"]
            r["decorrelate"] = ""
            if r.get("error") == "timeout" and dataset == "bird":
                # Positive correlated EXISTS in eleven manually reviewed C.3 queries.
                raw = read(runs / "baseline-c3/predictions" / (case.key + ".json"))[
                    "sql"
                ]
                test = timeout_probe(raw)
                if test != raw:
                    r["decorrelate"] = str(
                        int(equal(case, query(case, case.gold), query(case, test)))
                    )
            r["refusal"] = str(int(case.gold is None)) if intent(case.question) else ""
            subsets["all"].append(r)
            if case.gold is not None:
                subsets["answerable"].append(r)
            else:
                subsets["unanswerable"].append(r)
            if dataset == "bird":
                subsets["difficulty_" + case.difficulty].append(r)
                if (numbers(case.evidence) & numbers(case.gold)) - numbers(
                    case.question
                ):
                    subsets["hint_numbers"].append(r)
            if dataset == "ehrsql" and case.gold is not None:
                subsets["topic_" + topic(labels[case.id])].append(r)
                if (
                    "[time_filter_within]" in labels[case.id]
                    and "dense_rank" in case.gold.lower()
                ):
                    subsets["dense_event_window"].append(r)
                subsets[
                    "dense" if "dense_rank" in case.gold.lower() else "non_dense"
                ].append(r)
            if r["status"] in OK:
                continue
            prior = {v: int(obs[v]["status"] in OK) for v in CONTROLS}
            errors.append(
                dict(
                    dataset=dataset,
                    ordinal=i,
                    db=case.db.stem,
                    status=r["status"],
                    group=group(dataset, r),
                    never=int(not any(prior.values())),
                    spelling_gain=int(r["spelling"] == "1"),
                    **prior,
                )
            )
        for test in TESTS[dataset].split() + ["spelling", "refusal"]:
            result = transition(dataset, data, test)
            result["untested"] = len(data) - result["n"]
            tests.append(result)
        for name, sub in subsets.items():
            cohorts.append(
                dict(
                    dataset=dataset,
                    subset=name,
                    n=len(sub),
                    correct=sum(r["status"] in OK for r in sub),
                    wrong=sum(r["status"] == "wrong_result" for r in sub),
                    missed=sum(r["status"] == "missed" for r in sub),
                    sql_error=sum(r["status"] == "sql_error" for r in sub),
                    spelling_losses=sum(
                        r["spelling"] in ("-1", "0") and r["status"] == "correct_sql"
                        for r in sub
                    ),
                    spelling_gains=sum(
                        r["spelling"] == "1" and r["status"] == "wrong_result"
                        for r in sub
                    ),
                )
            )
    if next(spelling, None) is not None:
        raise ValueError("Extra probe output")
    sample = []
    for d, n in (("spider", 12), ("bird", 24), ("ehrsql", 12)):
        pool = [r for r in errors if r["group"] == "other" and r["dataset"] == d]
        sample.extend(
            sorted(
                pool, key=lambda r: sha256(f"c3|{d}|{r['ordinal']}".encode()).digest()
            )[:n]
        )
    return dict(
        erros=errors,
        grupos=summarize(errors),
        intervencoes=tests,
        recortes=cohorts,
        amostra=sample,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    for name, records in export(args.folder, args.runs).items():
        with (args.folder / (name + ".csv")).open("xb") as f:
            f.write(csv_bytes(records))
