"""Ranking diagnostics and study integrity."""

import csv

import pytest

from research.ranking import uses_dense
from research.tables import (
    PROJECTION,
    PROJECTION_STUDY,
    RANKING,
    RANKING_STUDY,
    study_variants,
    verify,
)


@pytest.mark.parametrize(
    "sql,expected",
    [
        (None, False),
        ("SELECT rank() OVER (ORDER BY x) FROM t", False),
        ("SELECT 'dense_rank()' AS x -- dense_rank()", False),
        ("SELECT a FROM t WHERE name='DENSE_RANK(' /* dense_rank() */", False),
        ("SELECT DeNsE_RaNk /* separate */ () OVER (ORDER BY score DESC) FROM t", True),
    ],
)
def test_dense_token(sql, expected):
    assert uses_dense(sql) is expected


def test_six_condition_study_design():
    assert study_variants(dict(schema_version=4, runs=RANKING)) == RANKING
    with pytest.raises(ValueError, match="design"):
        study_variants(dict(schema_version=4, runs=PROJECTION))


def read(name, study=RANKING_STUDY):
    with (study / name).open(newline="") as f:
        return list(csv.DictReader(f))


def test_six_condition_export():
    verify(RANKING_STUDY)
    outcomes = read("outcomes.csv")
    assert len(outcomes) == 16182
    assert [r for r in outcomes if r["variant"] != "c2"] == read(
        "outcomes.csv", PROJECTION_STUDY
    )
    pairs = read("paired.csv")
    patterns = read("patterns.csv")
    assert len(pairs) == 105 and len(patterns) == 128
    for pair in pairs:
        if pair["after"] != "c2" or pair["before"] == "a":
            continue
        group = [
            r
            for r in patterns
            if r["dataset"] == pair["dataset"]
            and (
                pair["subset"] == "all"
                or (r["answerable"] == "1") == (pair["subset"] == "answerable")
            )
        ]
        for key, change in (("gained", "01"), ("lost", "10")):
            assert int(pair[key]) == sum(
                int(r["n"]) for r in group if r[pair["before"]] + r["c2"] == change
            )


def test_ranking_supplements():
    groups = read("ranking.csv")
    clinical = {r["subset"]: r for r in read("clinical-subsets.csv")}
    assert len(groups) == 24
    assert clinical["dense_rank"]["n"] == "167"
    assert clinical["no_dense_rank"]["n"] == "764"
    assert clinical["b1_tie_errors"]["n"] == "12"
    for r in clinical.values():
        assert int(r["c2"]) - int(r["b1"]) == int(r["gained"]) - int(r["lost"])
    for row in read("metrics.csv"):
        v, d = row["variant"], row["dataset"]
        group = [g for g in groups if g["variant"] == v and g["dataset"] == d]
        assert sum(int(g["correct"]) for g in group) == int(row["correct_sql"])
        assert sum(int(g["n"]) for g in group) == int(row["answerable"])
        for g in group:
            assert 0 <= int(g["dense_correct"]) <= int(g["dense_sql"]) <= int(g["n"])
            if d == "ehrsql":
                assert clinical[g["subset"]][v] == g["correct"]
            if g["subset"] == "dense_rank":
                assert int(g["dense_extra_columns"]) + int(
                    g["dense_one_column"]
                ) <= int(g["dense_sql"])
