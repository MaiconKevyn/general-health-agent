"""Check the completed P9.1 contrasts without rescoring or mixing historical runs."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from statistics import mean

from healthbench.prepare import digest
from healthbench.run import read
from .ablation_plan import SPEC
from .ablation_runner.store import Journal
from .paper2 import Paper2
from .priority9 import ARMS, PLAN


def cohort(config, inventory):
    population = SPEC / "population.json"
    if (
        config["protocol"] != Paper2.name
        or config["scope"] != "full"
        or config["model"] != "gpt-6-luna"
        or config["rep"] != 1
        or config["arms"] != ARMS
        or config["expected"]["predictions"] != 50593
        or config["p9"]["plan"] != digest(PLAN)
        or config["audit"] != digest(population)
    ):
        raise ValueError("Expected full P9.1 protocol")
    data = read(population)
    if config["positions"] != {k: list(range(v["n"])) for k, v in data.items()}:
        raise ValueError("Population drift")
    for name, info in data.items():
        path = inventory / name / "evaluation.json"
        if digest(path) != info["evaluation"]:
            raise ValueError("Unverified development mask")
        idx = [i for i, flag in enumerate(read(path)["development"]) if flag]
        if len(idx) != 100 or config["development"][name] != idx:
            raise ValueError("Development drift")


def aggregate(contrasts):
    """Retain directions and disjoint splits. RQ5 weights each health set equally."""
    core = [
        r
        for r in contrasts
        if r["rq"] in ("RQ3", "RQ5")
        or (
            r["dataset"] == "sihrd9"
            and r["intervention"] == "d1"
            and r["control"] == "c3"
        )
    ]
    means = {}
    for split in ("full", "development", "other"):
        deltas = {}
        for r in core:
            if (
                r["rq"] == "RQ5"
                and r["control"] == "d1"
                and (
                    r["intervention"] == "h14_nodoc"
                    and r["dataset"] == "sihrd9"
                    or r["intervention"] == "h14"
                    and r["scope"] == "undocumented"
                )
            ):
                item = r if split == "full" else r[split]
                deltas[r["dataset"]] = item["ex"]["delta_pp"]
        if set(deltas) != {"sihrd9", "eicu", "mimic_iii", "ehrsql"}:
            raise ValueError("Missing RQ5 health pairs")
        means[split] = dict(
            health=mean(deltas.values()),
            ehr=mean(v for k, v in deltas.items() if k != "sihrd9"),
        )
    return dict(rq5_mean_pp=means, contrasts=core)


def review(folder, inventory):
    path = (folder / "journal.sqlite").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        log = Journal(db, folder)
        cohort(log.config, inventory)
        if not (
            log.get("complete", "generation", log.identity)
            and log.get("complete", "scoring", log.identity)
            and (folder / "summary.json").is_file()
        ):
            raise ValueError("P9.1 incomplete. No partial outcomes read.")
        for stage in ("generation", "scoring"):
            log.check_seal(stage)
        if log.count("prediction") != 50593 or log.count("score") != 50593:
            raise ValueError("Missing predictions or scores")
        if log.count("intent") != log.count("call") or log.count(
            "attempt"
        ) != log.count("call") + log.count("recovery"):
            raise ValueError("Unreconciled calls")
        report = read(folder / "summary.json")
        if report["protocol"] != log.identity or report[
            "contrasts"
        ] != Paper2.contrasts(log):
            raise ValueError("Stale P9.1 contrasts")
        return aggregate(report["contrasts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    try:
        print(
            json.dumps(review(args.folder, args.inventory), indent=2, allow_nan=False)
        )
    except ValueError as exc:
        parser.exit(1, f"{exc}\n")
