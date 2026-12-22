"""Read only public artifacts. No generation, database queries or rescoring."""

import csv
import json
from pathlib import Path
import re

from research.ablation_runner import protocol
from research.paper2 import Paper2

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper/generalization"
TEX = (PAPER / "main.tex").read_text()
PLAN = (ROOT / "docs/plano-cientifico-paper-2.md").read_text()
STUDY = ROOT / "experiments/2026-12-21-h14"


def rows(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def test_manuscript_location_and_bibliography():
    title = re.search(r"\\title\{([^}]+)\}", TEX)[1].replace("~", " ")
    assert title in PLAN
    assert f"Solaris/Papers/{title}" in (ROOT / "AGENTS.md").read_text()
    assert "paper/generalization/main.tex" in (ROOT / "README.md").read_text()
    assert r"\bibliographystyle{IEEEtran}" in TEX
    assert TEX.count(r"\bibliography{references}") == 1
    assert r"\bibitem" not in TEX
    bib = (PAPER / "references.bib").read_text()
    keys = re.findall(r"^@(?!IEEEtranBSTCTL)\w+\{([^,]+),", bib, re.M)
    cites = re.findall(r"\\cite\{([^}]+)\}", TEX)
    assert len(keys) == len(set(keys))
    assert set(keys) == {key for group in cites for key in group.split(",")}


def test_development_table_preserves_pairs_and_denominators():
    metrics = {(r["dataset"], r["arm"]): r for r in rows(STUDY / "metrics.csv")}
    pairs = {
        r["dataset"]: r
        for r in rows(STUDY / "contrasts.csv")
        if r["arm"] == "h14" and r["control"] == "d1"
    }
    labels = {
        "sihrd9": "SIHRD9",
        "ehrsql": "MIMIC-IV",
        "eicu": "eICU",
        "mimic_iii": "MIMIC-III",
        "spider": "Spider",
        "bird": "BIRD",
    }
    expected = {}
    for db, name in labels.items():
        ref = metrics[db, "h14"]
        assert ref["n"] == pairs[db]["n"]
        expected[name] = [
            ref["n"],
            ref["unanswerable"],
            *(metrics[db, arm]["accepted"] for arm in ("d1", "h7", "h8", "h10", "h14")),
            pairs[db]["gains"],
            pairs[db]["losses"],
        ]
    expected["Total"] = [
        str(sum(map(int, column))) for column in zip(*expected.values(), strict=True)
    ]
    table = TEX.split(r"\label{tab:development}")[1].split(r"\bottomrule")[0]
    for name, values in expected.items():
        assert " & ".join([name, *values]) + r" \\" in table
    refused = {
        arm: sum(int(metrics[db, arm]["refused"]) for db in labels)
        for arm in ("h14", "d1")
    }
    assert (
        f"H.14 correctly refused {refused['h14']} of {expected['Total'][1]} "
        f"unanswerable questions, compared with {refused['d1']} for D.1." in TEX
    )
    decisions = rows(STUDY / "decisions.csv")
    active = sum(int(r["total"]) for r in decisions if r["decision"] != "skipped")
    assert f"{active} reviews" in TEX
    changes = [r for r in decisions if int(r["changed"])]
    assert [r["dataset"] for r in changes] == ["sihrd9"]
    assert f"All {changes[0]['changed']} accepted edits" in TEX


def test_plan_covers_source_and_transfer_dependencies():
    matrix = Paper2.verify()
    positions = {r["dataset"]: range(r["n"]) for r in matrix}
    primary = protocol.selection(Paper2.groups["RQ3"] | Paper2.groups["RQ5"], Paper2)
    selection = re.search(r"paper2 plan --variants (.+)", PLAN)[1].split()
    assert set(selection) == set(primary)
    for arms in (primary, Paper2.groups["core"], Paper2.arms):
        config = dict(positions=positions, arms=arms)
        count = protocol.describe(matrix, config, Paper2)["predictions"]
        formatted = f"{count:,}".replace(",", ".")
        assert f"| {len(arms)} | {formatted} |" in PLAN.replace("**", "")
    population = json.loads(
        (ROOT / "experiments/ablation/v1/population.json").read_text()
    )
    total = sum(item["n"] for item in population.values())
    answerable = sum(item["answerable"] for item in population.values())
    assert f"{total:,} questions" in TEX
    assert (
        f"{answerable:,} are answerable and {total - answerable:,} are unanswerable"
        in TEX
    )
    overlap = rows(ROOT / "experiments/2026-12-22-audit/development.csv")
    seen = sum(int(row["seen_family"]) for row in overlap)
    remaining = sum(int(row["remaining_answerable"]) for row in overlap)
    assert f"{seen:,} of the remaining {remaining:,} answerable questions" in TEX
