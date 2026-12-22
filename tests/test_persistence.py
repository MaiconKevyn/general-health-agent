"""Selection, negative controls and diagnostic probes for the RQ3 supplement."""

from collections import Counter
from contextlib import closing
import sqlite3

import pytest

from research import persistence_tables as p
from research import persistence_report as report
from research.persistence_probes import (
    inspect_pair,
    ranked_rows,
    without_nulls,
    without_defaults,
    same,
    reversed_sequence,
)
from research.persistence_replay import compare


def test_position_and_nulls_are_separable():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
            CREATE TABLE chartevents(row_id INT, charttime INT, valuenum REAL);
            INSERT INTO chartevents VALUES(1,1,2),(2,2,6),(3,2,11),(4,3,NULL);
        """)

        def run(q):
            return db.execute(q).fetchall()

        minimum = "select chartevents.charttime from chartevents where 1 order by valuenum limit 1"
        assert run(minimum) == [(3,)]
        assert inspect_pair(
            "extreme", "missing", [minimum], [[(-1,)], *([[(1,)]] * 3)], run
        ) == ("exclude_null", 3)
        stmt = """(SELECT valuenum FROM chartevents WHERE charttime<3 AND charttime=(
            SELECT DISTINCT chartevents.charttime FROM chartevents WHERE charttime<3
            ORDER BY chartevents.charttime DESC LIMIT 1 OFFSET {}))"""
        q = "SELECT " + stmt.format(0) + " - " + stmt.format(1)
        assert run(q) == [(4,)]
        assert run(ranked_rows(q, keep_clock=True)) == [(9,)]
        assert run(ranked_rows(q)) == [(5,)]
        assert run(without_nulls(q)) == run(q)
        with pytest.raises(ValueError):
            ranked_rows("SELECT 1")


def test_unknown_multiplicity_and_orientation():
    with closing(sqlite3.connect(":memory:")) as db:

        def run(q):
            return db.execute(q).fetchall()

        q = "SELECT coalesce(sum(x),0) from (select NULL x)"
        assert run(q) == [(0,)] and run(without_defaults(q)) == [(None,)]
        assert inspect_pair(
            "zero", "day30", ["", q, q, q], [[(None,)], *([[(0,)]] * 3)], run
        ) == ("remove_zero", 3)
        assert not same([(1,)], [(1,), (1,)])
        assert same([(1,), (2,)], [(2,), (1,)])
        assert inspect_pair(
            "multiplicity",
            "duplicate",
            ["SELECT 1 UNION ALL SELECT 1"],
            [[(1,), (1,)], *([[(1,)]] * 3)],
            run,
        ) == ("distinct", 3)
        with pytest.raises(ValueError, match="not drawn"):
            inspect_pair("tied_value", "ties", [""], [[(1,), (2,)], [(3,)]], run)
        q = "SELECT t1.diagnosistime < t2.diagnosistime FROM (SELECT 2 diagnosistime) t1, (SELECT 1 diagnosistime) t2"
        assert run(q) == [(0,)] and run(reversed_sequence(q)) == [(1,)]
        with pytest.raises(ValueError):
            reversed_sequence("SELECT 1")


def test_private_replay_rejects_control_drift(tmp_path):
    path = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("create table t(x)")
    case = (
        "eicu",
        "1",
        "",
        ["select 1", "select 0", "select 1", "select 1"],
        lambda x: x,
    )
    with pytest.raises(ValueError, match="Control drift"):
        compare(case, {("eicu", "original"): path}, [], {})


def test_guard_duplicates_and_missing_witness():
    with pytest.raises(ValueError, match="Duplicate"):
        p.indexed(b"a,b\n1,2\n1,3\n", ["a"])
    with pytest.raises(ValueError, match="Mismatch"):
        p.make_cases({}, {}, {})


def test_shared_template_sampling_keeps_all_schemas_together():
    # Identical cluster profiles should have a degenerate interval.
    tags = {(db, i): i for i in range(5) for db in p.DBS}
    events = {k for k in tags if k[0] == "mimic_iv"}
    assert p.bootstrap(tags, events, tags, draws=50) == pytest.approx(
        (100 / 3, 100 / 3)
    )


def test_reconstruction_and_explorer(monkeypatch):
    data = p.build()
    for name, blob in data.items():
        assert blob == (p.STUDY / name).read_bytes()
    cases = p.rows(data["cases.csv"])
    assert len(cases) == 93
    assert Counter(c["category"] for c in cases) == {
        "ambiguous": 52,
        "agent": 6,
        "reference": 12,
        "mixed": 1,
        "multiplicity": 11,
        "zero_policy": 11,
    }
    assert sum(int(c["all_pred_equal"]) for c in cases) == 85
    assert sum(int(c["retained"]) for c in cases) == 39
    assert sum(c["distinct_texts"] == "3" for c in cases) == 84
    assert Counter(c["mini_common"] for c in cases) == {"": 20, "0": 6, "1": 67}
    assert sum(len(c["scenarios"].split()) for c in cases) == 118
    assert set(report.MECHANISMS) == p.CATEGORY.keys()
    assert {
        c["probe"] for c in p.rows((p.STUDY / "probes.csv").read_bytes())
    } == report.TESTS.keys()
    trials = p.rows((p.STUDY / "positions.csv").read_bytes())
    assert len(trials) == 66
    assert Counter(t["tie"] for t in trials if t["scenario"] == "ties") == {
        "3": 7,
        "0": 9,
    }
    assert [(r["n"], r["events"]) for r in p.rows(data["intervals.csv"])] == [
        ("1899", "93"),
        ("1899", "39"),
        ("1429", "67"),
        ("126", "102"),
    ]
    monkeypatch.setattr(report, "build", lambda: data)
    page = report.render()
    assert page.count("<details ") == 93 and page.count("<li>") == 118
    assert "PRIVATE" not in page


def test_manuscript_reports_observed_endpoints():
    text = (p.ROOT / "paper/main.tex").read_text()
    figures = p.rows((p.STUDY / "intervals.csv").read_bytes())[0]
    fmt = rf"{int(figures['events'])} ({float(figures['pct']):.2f}\%, 95\% interval {float(figures['low']):.2f}--{float(figures['high']):.2f}\%)"
    assert fmt in text
    assert f"{figures['event_templates']} distinct templates across schemas" in text
    kept = {
        a["filter"]: a["common"]
        for a in p.rows((p.STUDY / "sensitivity.csv").read_bytes())
        if a["dataset"] == "all"
    }
    assert (
        f"left {kept['neither']} persistent cases, including {kept['dates']} under date shifts alone"
        in text
    )
    assert "These mechanisms remain hypotheses" in text
    assert "without rescoring" in text
    assert "research.persistence_tables" in text
