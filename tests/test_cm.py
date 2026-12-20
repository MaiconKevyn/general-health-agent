"""Component Matching is a separate, read-only diagnostic."""

import csv
from types import SimpleNamespace

import pytest

from healthbench import cm
from research import cm_study as study


def test_score_and_denominators(monkeypatch):
    def score(pair):
        return SimpleNamespace(score=0.625, error_message=None, is_correct=False)

    monkeypatch.setattr(
        cm, "evaluator", lambda: (SimpleNamespace(evaluate=score), lambda *x: x)
    )
    rows = [
        ("demo", "1", "select a from t", "select b from t"),
        ("demo", "2", "select a from t", None),
        ("demo", "3", None, "select a from t"),
        ("other", "1", None, None),
    ]
    assert cm.summarize(rows) == {
        "demo": {"answerable": 2, "cm_pct": 31.25},
        "other": {"answerable": 0, "cm_pct": None},
    }
    assert cm.component_match("select 1", " ") == 0
    with pytest.raises(ValueError, match="Empty reference"):
        cm.component_match(" ", "select 1")
    with pytest.raises(ValueError, match="Duplicate"):
        cm.summarize([*rows, rows[0]])
    with pytest.raises(ValueError, match="Empty evaluation"):
        cm.summarize([])


def test_reject_corrupt_evaluator_and_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(cm, "DIRECTORY", tmp_path)
    (tmp_path / "base_metrics.py").write_text("bad")
    with pytest.raises(ValueError, match="Unexpected evaluator"):
        cm.sources()
    failed = SimpleNamespace(evaluate=lambda _: SimpleNamespace(error_message="failed"))
    monkeypatch.setattr(cm, "evaluator", lambda: (failed, lambda *args: args))
    with pytest.raises(ValueError, match="CM scoring failed"):
        cm.component_match("select 1", "select 2")


def test_paired_results(monkeypatch):
    monkeypatch.setattr(study, "SIZES", {"demo": (4, 3)})
    rows = [
        dict.fromkeys(study.COLUMNS, 0.5) | dict(dataset="demo", ordinal=i, luna_d1=x)
        for i, x in enumerate([1, 0, 0.5], 1)
    ]
    result = list(study.aggregate(rows))
    assert result[2] == dict(
        dataset="demo",
        variant="luna_d1",
        answerable=3,
        cm_pct="50.000000",
        gains=1,
        losses=1,
        ties=1,
    )
    with pytest.raises(ValueError, match="Duplicate"):
        list(study.aggregate([*rows, rows[0]]))
    with pytest.raises(ValueError, match="Incomplete"):
        list(study.aggregate(rows[:-1]))


def test_published_cohorts():
    for filename in ["metrics.csv", "sensitivity.csv"]:
        with (study.STUDY / filename).open() as f:
            rows = list(csv.DictReader(f))
        assert [(r["dataset"], r["variant"], int(r["answerable"])) for r in rows] == [
            (ds, name, n)
            for ds, (_, n) in study.SIZES.items()
            for name in study.COLUMNS
        ]
        assert sum(int(r["answerable"]) for r in rows) == 24335
        for r in rows:
            assert 0 <= float(r["cm_pct"]) <= 100
            if r["variant"].endswith("_d1"):
                assert sum(int(r[x]) for x in ["gains", "losses", "ties"]) == int(
                    r["answerable"]
                )
        if filename == "sensitivity.csv":
            assert sum(int(r["changed"]) for r in rows) == 1135


@pytest.mark.integration
def test_upstream_examples():
    if not cm.DIRECTORY.exists():
        pytest.skip("Prepare with python -m healthbench.cm --prepare")
    assert cm.component_match("select a from t", "select a from t") == 1
    assert cm.component_match("select a from t", "select a from t;") == pytest.approx(
        0.8
    )
    assert cm.component_match("select a from t", "select b from u") == pytest.approx(
        0.55
    )
