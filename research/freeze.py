"""Export only measurements from completed, aligned HealthBench runs."""

import argparse
import csv
import json
import math
import platform
from collections import Counter
from pathlib import Path

from healthbench.datasets import load
from healthbench.prepare import digest
from healthbench.run import fingerprint, read
from healthbench.score import estimate_usd
from .tables import (
    DESIGNS,
    ROOT,
    SIZES,
    aggregate,
    csv_bytes,
    sha,
    tables,
    verify,
)


def check_totals(rows, stats):
    observed = aggregate(rows)
    if Counter(r["status"] for r in rows) != stats["status"]:
        raise ValueError("Status distribution differs from score report")
    for source, field in (
        ("n", "n"),
        ("ex_pct", "ex_answerable_pct"),
        ("answerable", "answerable"),
        ("rs0", "rs0"),
        ("rs10", "rs10"),
        ("coverage_pct", "coverage_pct"),
        ("recall_abstention_pct", "abstention_recall_pct"),
        ("usd", "usd"),
        ("input", "input"),
        ("output", "output"),
        ("p50_s", "p50_s"),
        ("p95_s", "p95_s"),
    ):
        x, y = observed[source], stats.get(field)
        if x != y and (x is None or y is None or not math.isclose(x, y, abs_tol=1e-8)):
            raise ValueError(f"Metric mismatch for {field}")


def measurements(folder, variant, cases, inventory, linked):
    cfg = read(folder / "config.json")
    report = read(folder / "summary.json")
    if (
        cfg != report["protocol"]
        or cfg.get("variant", "a") != variant
        or cfg["evidence"]
    ):
        raise ValueError(f"Unexpected protocol for {variant}")
    if read(folder / "dataset.json") != inventory:
        raise ValueError("Input fingerprint changed")
    for key in ("audit", "dataset"):
        if digest(folder / f"{key}.json") != cfg[key]:
            raise ValueError(f"Changed {key}")
    if report["scorer_sha256"] != digest(ROOT / "healthbench/score.py"):
        raise ValueError("Changed scorer")
    paths = {p.stem: p for p in (folder / "predictions").glob("*.json")}
    if set(paths) != set(inventory["cases"]):
        raise ValueError("Extra or missing prediction")
    actual = sha("".join(digest(paths[c.key]) for c in cases).encode())
    if actual != report["prediction_sha256"]:
        raise ValueError("Predictions differ from scoring inputs")
    result = []
    counts = Counter()
    responses = set()
    with (folder / "cases.csv").open(newline="") as fp:
        for case, row in zip(cases, csv.DictReader(fp), strict=True):
            pred = read(paths[case.key])
            if (
                pred["model"] != cfg["model"]
                or not pred.get("response_id")
                or pred["response_id"] in responses
                or case.key != row["key"]
                or case.key != pred["key"]
                or row["dataset"] != case.dataset
                or row["db"] != case.db.stem
                or row["answerable"] != str(case.gold is not None)
                or row["elapsed_s"] != str(pred["elapsed_s"])
                or row["input"] != str(pred["usage"]["prompt_tokens"])
                or row["output"] != str(pred["usage"]["completion_tokens"])
                or row["usd"] != str(estimate_usd(pred))
                or row["correct"]
                != str(row["status"] in ("correct_sql", "correct_abstention"))
            ):
                raise ValueError(f"Misaligned observation in {variant} at {case.key}")
            if variant != "a":
                count = pred["linked_columns"]
                if linked.setdefault(case.key, count) != count:
                    raise ValueError(f"Different value linking for {case.key}")
            if variant in ("b1", "c1", "c2", "c3") and "plan" in pred:
                raise ValueError(f"Unexpected plan in {variant}")
            responses.add(pred["response_id"])
            counts[case.dataset] += 1
            result.append(
                dict(
                    variant=variant,
                    dataset=case.dataset,
                    ordinal=counts[case.dataset],
                    db=case.db.stem,
                    answerable=str(int(case.gold is not None)),
                    status=row["status"],
                    elapsed_s=row["elapsed_s"],
                    input=row["input"],
                    output=row["output"],
                    usd=row["usd"],
                )
            )
    for name in SIZES:
        check_totals(
            [r for r in result if r["dataset"] == name], report["datasets"][name]
        )
    return result, dict(
        protocol=cfg,
        predictions=actual,
        scorer=report["scorer_sha256"],
        cases_csv=digest(folder / "cases.csv"),
        summary=digest(folder / "summary.json"),
    )


def freeze(
    runs, study, include_b1=False, include_c1=False, include_c2=False, include_c3=False
):
    if study.exists():
        raise FileExistsError(f"Choose a new study folder: {study}")
    cases = [c for name in SIZES for c in load(name)]
    inventory = fingerprint(cases)
    records = []
    sources = {}
    version = (
        5
        if include_c3
        else 4
        if include_c2
        else 3
        if include_c1
        else 2
        if include_b1
        else 1
    )
    variants = DESIGNS[version]
    linked = {}
    for v, dirname in variants.items():
        observations, sources[v] = measurements(
            runs / dirname, v, cases, inventory, linked
        )
        records.extend(observations)
    for field in ("agent", "model", "sdk", "audit", "dataset"):
        if len({r["protocol"][field] for r in sources.values()}) != 1:
            raise ValueError(f"Runs differ in {field}")
    for v in variants:
        if v != "a" and any(
            sources[v]["protocol"][key] != sources["b"]["protocol"][key]
            for key in ("linking", "pydantic")
        ):
            raise ValueError("Different value linking")
    if "b1" in variants:
        for v, module in (("b1", "output"), ("b2", "planning")):
            if sources[v]["protocol"][module] != digest(
                ROOT / f"healthbench/{module}.py"
            ):
                raise ValueError(f"Changed instructions for {v}")
    for v, modules in (
        ("c1", ("projection",)),
        ("c2", ("ranking", "sql_only")),
        ("c3", ("projection", "ranking", "sql_only", "combined")),
    ):
        if v not in variants:
            continue
        protocol = sources[v]["protocol"]
        if protocol["output"] != sources["b1"]["protocol"]["output"]:
            raise ValueError("Changed B.1 instructions")
        for module in modules:
            if protocol[module] != digest(ROOT / f"healthbench/{module}.py"):
                raise ValueError(f"Changed {v} {module}")
        runners = {digest(ROOT / "healthbench/run.py")}
        if v == "c1":
            # Frozen C.1 predates registration of C.2 in the runner.
            runners.add(
                "c127246c0ed783697117a40c9707e72959a5ee1bf2f945f35eb47f62b7aeb80a"
            )
        if v == "c2":
            runners.add(
                "da8204fd86498d84958b878ae4815943dd32b29241857ad3e9a2b981ae28193a"
            )
        if v == "c3":
            from healthbench.output import INSTRUCTIONS
            from healthbench.projection import PROJECTION
            from healthbench.ranking import RANKING

            if protocol["instructions_sha256"] != sha(
                (INSTRUCTIONS + PROJECTION + RANKING).encode()
            ):
                raise ValueError("Changed C.3 instruction composition")
        if protocol["runner"] not in runners:
            raise ValueError(f"Changed {v} runner")
        if v == "c2" and "projection" in protocol:
            raise ValueError("C.2 must be isolated from C.1")
    outcomes = csv_bytes(records)
    artifacts = {"outcomes.csv": outcomes, **tables(outcomes, variants)}
    manifest = dict(
        schema_version=version,
        runs=sources,
        files={name: sha(data) for name, data in artifacts.items()},
        inputs={k: v for k, v in inventory.items() if k != "cases"},
        export_platform=dict(os=platform.system(), arch=platform.machine()),
        lockfile=digest(ROOT / "requirements-lock.txt"),
    )
    study.mkdir(parents=True)
    for name, content in artifacts.items():
        (study / name).write_bytes(content)
    (study / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    )
    verify(study)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--study", type=Path, required=True)
    design = parser.add_mutually_exclusive_group()
    design.add_argument(
        "--include-c3",
        action="store_true",
        help="Export all seven variants through C.3",
    )
    design.add_argument(
        "--include-c2", action="store_true", help="Export all six variants through C.2"
    )
    design.add_argument(
        "--include-c1", action="store_true", help="Export all five variants through C.1"
    )
    design.add_argument(
        "--include-b1",
        action="store_true",
        help="Export the four-condition planning ablation",
    )
    args = parser.parse_args()
    freeze(
        args.runs,
        args.study,
        args.include_b1,
        args.include_c1,
        args.include_c2,
        args.include_c3,
    )
