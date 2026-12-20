"""Offline ranking diagnostics. No instructions or predictions are changed here."""

import argparse
import csv
import re
from collections import Counter
from pathlib import Path

from healthbench.datasets import load
from healthbench.evaluation import equal, query
from healthbench.run import read, fingerprint

from .projection import width
from .replay import check_inputs
from .tables import ROOT, study_variants, RANKING_STUDY, SIZES, csv_bytes, verify

# Skip comments and literal text. A function token alone does not establish
# that the SQL ranks the correct entity, score or population.
NON_CODE = re.compile(
    r"""'(?:''|[^'])*'|"(?:""|[^"])*"|\[[^\]]*\]|\x60[^\x60]*\x60|--[^\n]*|/\*.*?\*/""",
    re.S,
)
DENSE = re.compile(r"\bdense_rank\s*\(", re.I)


def uses_dense(sql):
    return bool(DENSE.search(NON_CODE.sub(" ", sql or "")))


def cohort(case):
    if case.dataset != "ehrsql":
        return "answerable"
    return "dense_rank" if "dense_rank" in case.gold.lower() else "no_dense_rank"


def diagnostics(study, runs):
    verify(study)
    manifest = read(study / "manifest.json")
    cases = [c for name in SIZES for c in load(name)]
    inputs = fingerprint(cases)
    inputs.pop("cases")
    if manifest["inputs"] != inputs:
        raise ValueError("Different reference inputs")
    with (study / "outcomes.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    controls = {
        v: [r["status"] == "correct_sql" for r in rows if r["variant"] == v]
        for v in ("b1", "c1")
    }
    results = []
    variants = study_variants(manifest)
    if "c2" not in variants:
        raise ValueError("Ranking diagnostics require at least C.2")
    for v, name in variants.items():
        folder = runs / name
        check_inputs(folder, manifest["runs"][v], cases)
        group = (r for r in rows if r["variant"] == v)
        groups = {}
        for c, r, prior, projection in zip(
            cases, group, controls["b1"], controls["c1"], strict=True
        ):
            if c.gold is None:
                continue
            pred = read(folder / "predictions" / (c.key + ".json"))
            if (
                c.key != pred["key"]
                or r["dataset"] != c.dataset
                or r["answerable"] != "1"
            ):
                raise ValueError("Misaligned prediction")
            subset = cohort(c)
            counts = groups.setdefault((c.dataset, subset), Counter())
            sql = pred.get("sql")
            dense = uses_dense(sql)
            executed = r["status"] in ("correct_sql", "wrong_result")
            hit = r["status"] == "correct_sql"
            counts["n"] += 1
            counts["executed"] += executed
            counts["correct"] += hit
            counts["dense_sql"] += dense
            counts["dense_correct"] += dense and hit
            counts["dense_gain_vs_b1"] += dense and hit and not prior
            counts["dense_loss_vs_b1"] += dense and prior and not hit
            counts["gain_vs_c1"] += hit and not projection
            counts["loss_vs_c1"] += projection and not hit
            if subset == "dense_rank" and executed:
                # This cohort has single-column references. Measure width independently,
                # including when the result contains no rows.
                if width(c, c.gold) != 1:
                    raise ValueError("Changed reference shape")
                one = width(c, sql) == 1
                # Post-hoc sensitivity analysis only. Preserve official decisions.
                if not one:
                    gold = query(c, c.gold)
                    actual = query(c, sql)
                    if equal(c, gold, actual) != hit:
                        raise ValueError(f"Changed clinical result at {c.key}")
                    first = equal(c, gold, [row[:1] for row in actual])
                    counts["first_gain"] += first and not hit
                    counts["first_loss"] += hit and not first
                counts["one_column"] += one
                counts["dense_one_column"] += dense and one
                counts["dense_extra_columns"] += dense and not one
                counts["wrong_extra_columns"] += not hit and not one
        for (d, subset), counts in groups.items():
            fields = (
                "one_column",
                "dense_one_column",
                "dense_extra_columns",
                "wrong_extra_columns",
                "first_gain",
                "first_loss",
            )
            results.append(
                dict(
                    dataset=d,
                    subset=subset,
                    variant=v,
                    **{
                        k: counts[k]
                        for k in (
                            "n",
                            "executed",
                            "correct",
                            "dense_sql",
                            "dense_correct",
                            "dense_gain_vs_b1",
                            "dense_loss_vs_b1",
                            "gain_vs_c1",
                            "loss_vs_c1",
                        )
                    },
                    **{k: counts[k] if subset == "dense_rank" else "" for k in fields},
                )
            )
    return csv_bytes(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--study", type=Path, default=RANKING_STUDY)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    content = diagnostics(args.study, args.runs)
    with args.output.open("xb") as f:
        f.write(content)
    print(content.decode())
