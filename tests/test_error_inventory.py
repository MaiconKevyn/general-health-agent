"""Offline diagnostic checks with public aggregates and synthetic SQLite rows."""

import csv
import sqlite3
from collections import Counter

import pytest

from research.error_inventory import OK, classify, transition
from research.tables import ABLATION_STUDY, ROOT

DOC = ROOT / "docs/diagnostico-baseline-b1"


def read(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def test_coverage_of_b1_errors():
    rows = read(ABLATION_STUDY / "outcomes.csv")
    by_variant = {
        (r["variant"], r["dataset"], r["ordinal"]): r["status"] in OK for r in rows
    }
    actual = Counter()
    for (v, d, i), correct in by_variant.items():
        if v == "b1" and not correct:
            actual[d, "n"] += 1
            actual[d, "regression_vs_b"] += by_variant["b", d, i]
            actual[d, "never_correct"] += not any(
                by_variant[c, d, i] for c in ("a", "b", "b2")
            )
    reported = Counter()
    for r in read(DOC / "grupos.csv"):
        for k in ("n", "regression_vs_b", "never_correct"):
            reported[r["dataset"], k] += int(r[k])
    assert reported == actual


def test_transitions():
    rows = [
        {"status": s, "x": x}
        for s, x in (
            ("correct_sql", "0"),
            ("correct_sql", ""),
            ("wrong_result", "1"),
            ("wrong_result", "-1"),
        )
    ]
    assert transition("bird", rows, "x") == dict(
        dataset="bird", probe="x", n=3, errors=1, gained=1, lost=1, net=0
    )
    for r in read(DOC / "intervencoes.csv"):
        assert int(r["gained"]) - int(r["lost"]) == int(r["net"])
        assert int(r["gained"]) + int(r["lost"]) <= int(r["n"])


def test_primary_label_precedence():
    r = dict(status="wrong_result", metric="1", combined_rank="1", dense="1")
    assert classify("ehrsql", r) == "metric"
    assert classify("ehrsql", dict(r, metric="0")) == "combined_rank"
    assert classify("bird", dict(status="sql_error", error="timeout")) == "timeout"


def test_ties_and_measure():
    pytest.importorskip("sqlglot")
    from research import probes

    db = sqlite3.connect(":memory:")
    try:
        db.executescript("CREATE TABLE t(x); INSERT INTO t VALUES (1),(1),(2),(3);")
        sql = "SELECT x,COUNT(*) AS n FROM t GROUP BY x ORDER BY n DESC LIMIT 2"
        base, ranked = probes.ranked(sql)
        assert db.execute(base).fetchall() == db.execute(sql).fetchall()
        assert sorted(db.execute(ranked)) == [(1, 2, 1), (2, 1, 2), (3, 1, 2)]
        assert probes.ranked(sql + " OFFSET 1") is None
        assert probes.measure("SELECT x, AVG(y) FROM t GROUP BY x") == 1
        assert probes.measure("SELECT x, AVG(y), MAX(z) FROM t GROUP BY x") == 0
    finally:
        db.close()


def test_targeted_equality_and_timeout_controls():
    pytest.importorskip("sqlglot")
    from research import probes

    q = "SELECT 'x = ''a''' FROM t WHERE x='a' AND y='b' AND x!='z' -- x='d'"
    assert probes.nocase(q, "x") == q.replace("x='a'", "x='a' COLLATE NOCASE")
    sql = "SELECT id FROM t WHERE NOT EXISTS (SELECT 1 FROM z WHERE z.id=t.id)"
    assert probes.timeout_probe(sql) == sql
