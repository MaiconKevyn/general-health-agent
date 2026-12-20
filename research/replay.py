"""Re-score saved predictions offline and compare with a frozen study."""

import argparse
import csv
import shutil
from pathlib import Path

from healthbench.datasets import load
from healthbench.prepare import digest
from healthbench.run import read, validate
from healthbench.score import evaluate_all
from .tables import DEFAULT, ROOT, SIZES, study_variants, sha, verify


def check_inputs(folder, reference, cases):
    if read(folder / "config.json") != reference["protocol"]:
        raise ValueError(f"Protocol mismatch: {folder}")
    for name in ("dataset", "audit"):
        if digest(folder / f"{name}.json") != reference["protocol"][name]:
            raise ValueError(f"Changed {name}: {folder}")
    paths = {p.stem: p for p in (folder / "predictions").glob("*.json")}
    if set(paths) != {c.key for c in cases}:
        raise ValueError(f"Missing or extra predictions: {folder}")
    if (
        sha("".join(digest(paths[c.key]) for c in cases).encode())
        != reference["predictions"]
    ):
        raise ValueError(f"Changed predictions: {folder}")
    if digest(ROOT / "healthbench/score.py") != reference["scorer"]:
        raise ValueError("Changed scorer")


def status_changes(study, variant, folder, cases):
    """Report only ordinals and classifications, never query text or results."""
    with (
        (study / "outcomes.csv").open(newline="") as original,
        (folder / "cases.csv").open(newline="") as current,
    ):
        rows = (r for r in csv.DictReader(original) if r["variant"] == variant)
        for case, before, after in zip(
            cases, rows, csv.DictReader(current), strict=True
        ):
            if case.key != after["key"] or case.dataset != before["dataset"]:
                raise ValueError("Misaligned replay")
            if before["status"] != after["status"]:
                yield (
                    f"{variant}/{case.dataset} ordinal {before['ordinal']}: "
                    f"{before['status']} -> {after['status']}"
                )


def replay(study, runs, out, workers):
    verify(study)
    manifest = read(study / "manifest.json")
    reference = manifest["runs"]
    cases = [case for name in SIZES for case in load(name)]
    if out:
        out.mkdir(mode=0o700, parents=True, exist_ok=False)
        validate(out, cases)
    differences = []
    for variant, name in study_variants(manifest).items():
        source = runs / name
        expected = reference[variant]
        check_inputs(source, expected, cases)
        folder = source
        if out:
            folder = out / name
            folder.mkdir()
            for filename in ("dataset.json", "audit.json"):
                shutil.copyfile(out / filename, folder / filename)
            shutil.copyfile(source / "config.json", folder / "config.json")
            shutil.copytree(source / "predictions", folder / "predictions")
            check_inputs(folder, expected, cases)
            evaluate_all(folder, workers)
        else:
            validate(folder, cases)
        for filename, key in (("cases.csv", "cases_csv"), ("summary.json", "summary")):
            if digest(folder / filename) != expected[key]:
                differences.append(str(folder / filename))
                if key == "cases_csv":
                    differences.extend(status_changes(study, variant, folder, cases))
    if differences:
        raise ValueError("Different results: " + ", ".join(differences))
    print("Verified all sets of predictions, case files and score reports.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=DEFAULT)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--workers", type=int, default=4)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="New directory for independent scoring")
    mode.add_argument(
        "--check-only",
        action="store_true",
        help="Verify existing results without scoring",
    )
    args = parser.parse_args()
    replay(args.study, args.runs, args.out, args.workers)
