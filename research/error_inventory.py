"""Summarize offline probes. Detailed rows stay in the private run folder."""

import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from .tables import ABLATION_STUDY, csv_bytes

TESTS = {
    "spider": "first inner cast nocase limit_one count_all remove_distinct reference_case reference_spaces",
    "bird": "first decorrelate sentinels element",
    "ehrsql": "first first_bool measure_only metric title_rank_metric title nocase rank rank_metric rank_metric_all combined combined_metric combined_rank",
}
# Order matters only for assigning one descriptive group per failure.
GROUPS = {
    "spider": "reference_spaces reference_case inner cast nocase",
    "bird": "sentinels element precision",
    "ehrsql": "metric nocase rank combined_metric combined_rank",
}
OK = {"correct_sql", "correct_abstention"}


def classify(dataset, row):
    if row["status"] == "sql_error":
        return row["error"]
    if row["status"] != "wrong_result":
        return row["status"]
    for field in GROUPS[dataset].split():
        if row.get(field) == "1":
            return field
    if row["projection"]:
        return "projection"
    for field in ("one_of_many", "dense", "empty"):
        if row.get(field) == "1":
            return field
    if int(row["cp"]) and int(row["cg"]) and row["cp"] != row["cg"]:
        return "width"
    return "other"


def transition(dataset, rows, test):
    subset = [r for r in rows if r[test] != ""]
    gained = sum(r["status"] not in OK and r[test] == "1" for r in subset)
    lost = sum(r["status"] in OK and r[test] != "1" for r in subset)
    return dict(
        dataset=dataset,
        probe=test,
        n=len(subset),
        errors=sum(r[test] == "-1" for r in subset),
        gained=gained,
        lost=lost,
        net=gained - lost,
    )


def sample(dataset, rows):
    pool = [r for r in rows if r["dataset"] == dataset and r["group"] == "other"]

    def score(r):
        return sha256(f"b1|{dataset}|{r['ordinal']}".encode()).digest()

    return sorted(pool, key=score)[: 20 if dataset == "bird" else 10]


def inventory(folder):
    by_dataset = defaultdict(lambda: defaultdict(dict))
    with (ABLATION_STUDY / "outcomes.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            by_dataset[row["dataset"]][int(row["ordinal"])][row["variant"]] = row
    errors, tests, groups = [], [], []
    for dataset, names in TESTS.items():
        with (folder / f"{dataset}.csv").open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        if dataset == "ehrsql":
            # Apply projection outside the subset with an eligible ranking.
            for row in rows:
                row["rank_metric_all"] = row["rank_metric"] or row["metric"]
        if len(rows) != len(by_dataset[dataset]):
            raise ValueError(dataset)
        for i, r in enumerate(rows, 1):
            outcomes = by_dataset[dataset][i]
            if r["status"] != outcomes["b1"]["status"]:
                raise ValueError((dataset, i))
            if r["status"] in OK:
                continue
            errors.append(
                dict(
                    dataset=dataset,
                    ordinal=i,
                    db=outcomes["b1"]["db"],
                    status=r["status"],
                    group=classify(dataset, r),
                    **{v: int(outcomes[v]["status"] in OK) for v in ("a", "b", "b2")},
                )
            )
        tests.extend(transition(dataset, rows, t) for t in names.split())
        counts = Counter(r["group"] for r in errors if r["dataset"] == dataset)
        for group, n in counts.most_common():
            subset = [
                r for r in errors if r["dataset"] == dataset and r["group"] == group
            ]
            groups.append(
                dict(
                    dataset=dataset,
                    group=group,
                    n=n,
                    regression_vs_b=sum(r["b"] for r in subset),
                    never_correct=sum(
                        not (r["a"] or r["b"] or r["b2"]) for r in subset
                    ),
                )
            )
    return {
        "erros": errors,
        "grupos": groups,
        "intervencoes": tests,
        "amostra": [r for d in TESTS for r in sample(d, errors)],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    folder = parser.parse_args().folder
    for name, rows in inventory(folder).items():
        (folder / f"{name}.csv").write_bytes(csv_bytes(rows))
