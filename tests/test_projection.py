"""Regression tests for C.1 and its five-way experiment."""

import csv
import sqlite3
from contextlib import closing

import pytest

from healthbench.datasets import Case
from research.projection import describe, width
from research.tables import (
    PROJECTION,
    ABLATION_STUDY,
    PROJECTION_STUDY,
    verify,
    study_variants,
)


def test_projection_design():
    assert study_variants(dict(schema_version=3, runs=PROJECTION)) == PROJECTION
    with pytest.raises(ValueError, match="design"):
        study_variants(dict(schema_version=3, runs={"c1": "only"}))


def test_observed_width_includes_empty_outputs(tmp_path, monkeypatch):
    monkeypatch.setattr("research.projection.scorers", lambda: (None, None, None))
    path = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE records (label TEXT, score INTEGER)")
    case = Case("bird", "0", path, "", None)
    assert width(case, "SELECT * FROM records WHERE 0;") == 2
    assert (
        width(case, "WITH x AS (SELECT * FROM records) SELECT sum(score) FROM x") == 1
    )


def test_projection_and_result_are_separate():
    observations = [
        (1, 2, 1, False, False),
        (1, 2, 1, False, True),
        (2, 2, 1, True, False),
        (2, 2, 2, False, True),
    ]
    result = describe("test", "all", observations)
    assert result["width_fixed"] == 2 and result["width_broken"] == 1
    assert result["ex_gain"] == 2 and result["ex_gains_fixed"] == 1
    assert result["ex_loss"] == result["ex_losses_broken"] == 1
    assert describe("test", "multiple", observations)["n"] == 2


def test_five_variants_preserve_all_controls():
    verify(PROJECTION_STUDY)
    with (PROJECTION_STUDY / "outcomes.csv").open() as fp:
        rows = list(csv.DictReader(fp))
    with (ABLATION_STUDY / "outcomes.csv").open() as fp:
        assert [r for r in rows if r["variant"] != "c1"] == list(csv.DictReader(fp))
    assert len(rows) == 13485
    with (PROJECTION_STUDY / "paired.csv").open() as fp:
        pairs = list(csv.DictReader(fp))
    with (PROJECTION_STUDY / "patterns.csv").open() as fp:
        patterns = list(csv.DictReader(fp))
    assert len(pairs) == 70 and len(patterns) == 64
    for pair in pairs:
        if (
            pair["after"] != "c1"
            or pair["before"] == "a"
            or pair["subset"] != "answerable"
        ):
            continue
        subset = [
            r
            for r in patterns
            if r["dataset"] == pair["dataset"] and r["answerable"] == "1"
        ]
        for key, change in (("gained", "01"), ("lost", "10")):
            assert int(pair[key]) == sum(
                int(r["n"]) for r in subset if r[pair["before"]] + r["c1"] == change
            )


def test_supplement_subsets_partition_and_pair():
    with (PROJECTION_STUDY / "projection-width.csv").open() as f:
        widths = list(csv.DictReader(f))
    for name in ("spider", "bird", "ehrsql"):
        total, single, multiple = [r for r in widths if r["dataset"] == name]
        for key in total.keys() - {"dataset", "subset"}:
            assert int(total[key]) == int(single[key]) + int(multiple[key])
        assert int(total["c1_width_ok"]) - int(total["b1_width_ok"]) == int(
            total["width_fixed"]
        ) - int(total["width_broken"])
        assert int(total["c1_ex"]) - int(total["b1_ex"]) == int(total["ex_gain"]) - int(
            total["ex_loss"]
        )
    with (PROJECTION_STUDY / "clinical-subsets.csv").open() as f:
        subsets = {r["subset"]: r for r in csv.DictReader(f)}
    assert int(subsets["b1_measure_errors"]["n"]) == 76
    assert int(subsets["b1_measure_errors"]["b1"]) == 0
    for r in subsets.values():
        assert (
            int(r["c1"]) - int(r["b1"])
            == int(r["gained"]) - int(r["lost"])
            == int(r["net"])
        )
