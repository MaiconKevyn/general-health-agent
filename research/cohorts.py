"""Reproduce the previously selected EHRSQL diagnostic subsets after scoring."""

import argparse
import csv
import json
from pathlib import Path

from .tables import ABLATION_STUDY, ROOT, csv_bytes, paired, sha, study_variants, verify


def clinical_subsets(study, probes=None):
    verify(study)
    manifest = json.loads((study / "manifest.json").read_text())
    raw = ROOT / "data/raw/ehrsql/data/mimic_iv/valid"
    for name in ("data.json", "label.json"):
        path = raw / name
        if (
            sha(path.read_bytes())
            != manifest["inputs"]["sha256"][str(path.relative_to(ROOT))]
        ):
            raise ValueError("EHRSQL release mismatch")
    ids = [r["id"] for r in json.loads((raw / "data.json").read_text())["data"]]
    labels = json.loads((raw / "label.json").read_text())
    annotated = json.loads((raw / "annotated.json").read_text())
    periods = {r["id"] for r in annotated if "unit_average" in r["template"]}
    diagnosis = ROOT / "docs/diagnostico-baseline-b/erros.csv"
    with diagnosis.open(encoding="utf-8-sig", newline="") as fp:
        boolean = {
            r["id"].removeprefix("ehrsql-")
            for r in csv.DictReader(fp)
            if r["id"].startswith("ehrsql-") and r["booleano"] == "True"
        }
    if len(periods) != 35 or len(boolean) != 25 or not (periods | boolean) <= set(ids):
        raise ValueError("Changed diagnostic subsets")
    dense = {key for key in ids if "dense_rank" in labels[key].lower()}
    with (study / "outcomes.csv").open(newline="") as fp:
        rows = [r for r in csv.DictReader(fp) if r["dataset"] == "ehrsql"]
    variants = study_variants(manifest)
    groups = {v: [r for r in rows if r["variant"] == v] for v in variants}
    after = next(v for v in ("c3", "c2", "c1", "b2") if v in variants)
    results = []
    subsets = [
        ("boolean_errors_b", boolean),
        ("unit_average", periods),
        ("dense_rank", dense),
    ]
    if after in ("c1", "c2", "c3"):
        if not probes:
            raise ValueError(
                "Provide --probes pointing to the B.1 diagnostic ehrsql.csv"
            )
        with probes.open(newline="") as fp:
            diagnostics = list(csv.DictReader(fp))
        recovered = set()
        rank_only = set()
        for key, row, reference in zip(ids, diagnostics, groups["b1"], strict=True):
            if row["key"] != "ehrsql-" + key or row["status"] != reference["status"]:
                raise ValueError("Misaligned B.1 probes")
            if row["status"] == "wrong_result" and row["measure_only"] == "1":
                recovered.add(key)
            if row["status"] == "wrong_result" and row["rank"] == "1":
                rank_only.add(key)
        if len(recovered) != 76:
            raise ValueError("Changed measure subset")
        subsets.append(("b1_measure_errors", recovered))
        if after in ("c2", "c3"):
            answerable = {key for key in ids if labels[key] != "null"}
            if len(dense) != 167 or len(rank_only) != 12 or not rank_only <= dense:
                raise ValueError("Unexpected B.1 ranking subsets")
            subsets.extend(
                [("no_dense_rank", answerable - dense), ("b1_tie_errors", rank_only)]
            )
    for name, members in subsets:
        selected = {
            v: [r for key, r in zip(ids, group, strict=True) if key in members]
            for v, group in groups.items()
        }
        if any(r["answerable"] != "1" for r in selected["b"]):
            raise ValueError("Unanswerable question in diagnostic subset")
        correct = {
            v: sum(r["status"] == "correct_sql" for r in group)
            for v, group in selected.items()
        }
        results.append(
            dict(subset=name, **correct, **paired(selected["b1"], selected[after]))
        )
    return csv_bytes(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=ABLATION_STUDY)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--probes", type=Path)
    args = parser.parse_args()
    data = clinical_subsets(args.study, args.probes)
    if args.output:
        with args.output.open("xb") as fp:
            fp.write(data)
    print(data.decode(), end="")
