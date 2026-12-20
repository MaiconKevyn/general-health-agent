"""Cross-check the four prompt cells and the seven-condition export."""

import csv

import pytest

from research.ablation import factorial
from research.tables import (
    COMBINED,
    COMBINED_STUDY,
    RANKING,
    RANKING_STUDY,
    study_variants,
    verify,
)


def read(name, study=COMBINED_STUDY):
    with (study / name).open(newline="") as f:
        return list(csv.DictReader(f))


def test_paired_interaction():
    rows = [
        dict(dataset="test", answerable="1", n=2, b1=0, c1=1, c2=1, c3=1),
        dict(dataset="test", answerable="1", n=3, b1=0, c1=0, c2=0, c3=1),
        dict(dataset="test", answerable="0", n=1, b1=1, c1=1, c2=1, c3=0),
    ]
    ex, refusals = factorial(rows)
    assert (ex["additive"], ex["interaction"], ex["interaction_pp"]) == (4, 1, 20)
    assert refusals["interaction_pp"] == -100


def test_combined_export():
    assert study_variants(dict(schema_version=5, runs=COMBINED)) == COMBINED
    with pytest.raises(ValueError, match="design"):
        study_variants(dict(schema_version=5, runs=RANKING))
    verify(COMBINED_STUDY)
    outcomes = read("outcomes.csv")
    assert len(outcomes) == 18879
    assert [r for r in outcomes if r["variant"] != "c3"] == read(
        "outcomes.csv", RANKING_STUDY
    )
    for name, n in (
        ("metrics", 21),
        ("by_database", 224),
        ("paired", 147),
        ("patterns", 256),
        ("factorial", 4),
    ):
        assert len(read(name + ".csv")) == n
    pairs = {
        (r["dataset"], r["subset"], r["before"], r["after"]): r
        for r in read("paired.csv")
    }
    for r in read("factorial.csv"):
        d = r["dataset"]
        kind = "answerable" if r["answerable"] == "1" else "unanswerable"

        def change(before, after, d=d, kind=kind, n=r["n"]):
            pair = pairs[d, kind, before, after]
            assert pair["n"] == n
            return int(pair["gained"]) - int(pair["lost"])

        diff = change("c1", "c3") - change("b1", "c2")
        assert diff == change("c2", "c3") - change("b1", "c1")
        assert diff == int(r["interaction"]) == int(r["c3"]) - int(r["additive"])
        assert float(r["interaction_pp"]) == round(100 * diff / int(r["n"]), 4)


def test_combined_clinical_diagnostics():
    ranking = read("ranking.csv")
    assert len(ranking) == 28
    assert [r for r in ranking if r["variant"] != "c3"] == read(
        "ranking.csv", RANKING_STUDY
    )
    clinical = {r["subset"]: r for r in read("clinical-subsets.csv")}
    for r in clinical.values():
        assert int(r["c3"]) - int(r["b1"]) == int(r["gained"]) - int(r["lost"])
    for r in read("metrics.csv"):
        if r["variant"] != "c3":
            continue
        group = [
            g for g in ranking if g["variant"] == "c3" and g["dataset"] == r["dataset"]
        ]
        assert sum(int(g["correct"]) for g in group) == int(r["correct_sql"])
        assert sum(int(g["n"]) for g in group) == int(r["answerable"])
        for g in group:
            if r["dataset"] == "ehrsql":
                assert g["correct"] == clinical[g["subset"]]["c3"]
