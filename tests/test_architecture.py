"""The agent never sees the evaluation, and every component has a decision."""

import ast
from dataclasses import fields
from pathlib import Path

from ablation.report import read
from healthbench.config import PRESETS, Config

ROOT = Path(__file__).resolve().parents[1]


def imported(path):
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield "." * node.level + (node.module or "")


def test_agent_never_imports_evaluation_or_ablation():
    files = list((ROOT / "healthbench").rglob("*.py"))
    assert len(files) > 10
    for path in files:
        depth = len(path.relative_to(ROOT / "healthbench").parts)
        for name in imported(path):
            assert name.split(".")[0] not in ("evaluation", "ablation", "results"), path
            assert len(name) - len(name.lstrip(".")) <= depth, path


def test_agent_has_no_benchmark_names():
    names = ("ehrsql", "mimic", "eicu", "sihrd9", "spider", "minidev", "internacao")
    for path in (ROOT / "healthbench").rglob("*.py"):
        text = path.read_text().lower()
        assert not [n for n in names if n in text], path


# Rejected by full evaluation or by a predefined stopping rule in screening.
LEAVING = {
    "values.py",
    "descriptions.py",
    "catalog.py",
    "vote.py",
    "reconstruction.py",
    "protection.py",
}


def test_components_are_registered_with_existing_modules():
    rows = read(ROOT / "ablation/components.csv")
    folder = ROOT / "healthbench/components"
    for row in rows:
        assert row["decision"] in ("fica", "sai", "aberta") and row["evidence"]
        if row["module"] == "histórico":
            assert row["decision"] == "sai"
        else:
            assert (folder / row["module"]).exists()
            assert (row["decision"] == "sai") == (row["module"] in LEAVING), row
    support = {"__init__.py", "prompt.py", "profile.py"}
    assert {p.name for p in folder.glob("*.py")} - support == {
        r["module"] for r in rows
    } - {"histórico"}


def test_each_control_changes_one_field():
    base = PRESETS["h10_nodoc"]
    assert base == Config()
    for name in ("h10", "cpt_ni", "cpt_none", "cpt_noval", "cpt_noground", "repair"):
        changed = [
            f.name
            for f in fields(Config)
            if getattr(base, f.name) != getattr(PRESETS[name], f.name)
        ]
        assert len(changed) == 1, name


def test_selected_v1_contains_only_the_retained_components():
    selected = PRESETS["selected-v1"]
    assert selected == Config(
        values=False,
        output_rules=True,
        spelling=True,
        descriptions="none",
        retrieval="simple",
        repair=True,
    )
    retained = {
        r["module"]
        for r in read(ROOT / "ablation/components.csv")
        if r["decision"] == "fica"
    }
    assert retained == {"output_rules.py", "spelling.py", "repair.py"}
