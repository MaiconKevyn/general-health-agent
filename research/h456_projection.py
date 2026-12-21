"""Post-hoc width diagnostic only. Never imported by the agent or collector."""

import argparse
from pathlib import Path

import sqlglot

from healthbench.prepare import digest
from healthbench.run import read
from . import h456_tables as tables, sample_sets
from .tables import csv_bytes


def width(sql):
    if not sql:
        return None
    try:
        fields = sqlglot.parse_one(sql, read="sqlite").selects
    except (sqlglot.errors.SqlglotError, RecursionError):
        return None
    if not fields or any(x.is_star for x in fields):
        return None
    return len(fields)


def diagnostic(out, h2):
    tables.verify()
    rec = tables.STUDY
    batch = tables.combine(
        tables.rows(rec / "controls.csv"), tables.rows(rec / "paired.csv")
    )
    manifests = {}
    for folder, study in [(out, rec), (h2, tables.prior.STUDY)]:
        path = folder / "responses.json"
        if digest(path) != read(study / "receipts.json")["responses"]:
            raise ValueError("Different predictions")
        manifests[folder] = read(path)
    arms = ("h2", *tables.ARMS)
    for dataset in ("ehrsql", "eicu", "mimic_iii"):
        cases, _ = sample_sets.load(dataset)
        records = [r for r in batch if r["dataset"] == dataset]
        selected = []
        wider = dict.fromkeys(arms, 0)
        for case, r in zip(cases, records, strict=True):
            if case.gold is None:
                continue
            expected = width(case.gold)
            for arm in arms:
                folder = h2 if arm == "h2" else out
                key = f"{dataset}/{arm}-{int(r['pair']) - 1}.json"
                if digest(folder / key) != manifests[folder][key]:
                    raise ValueError("Changed SQL")
                actual = width(read(folder / key).get("sql"))
                if expected and actual and actual > expected:
                    wider[arm] += 1
                    if (
                        arm == "h2"
                        and r["d1"] in tables.old.HITS
                        and r["h2"] == "wrong_result"
                    ):
                        selected.append(r)
        for arm in arms:
            yield dict(
                dataset=dataset,
                arm=arm,
                n=tables.old.EXPECTED[dataset],
                wider=wider[arm],
                prior_losses_wider=len(selected),
                recovered=sum(r[arm] in tables.old.HITS for r in selected),
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--h2", type=Path, required=True)
    args = parser.parse_args()
    print(csv_bytes(list(diagnostic(args.out, args.h2))).decode(), end="")
