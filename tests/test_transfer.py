"""Regression checks for original EHRSQL adaptation and publication gates."""

from types import SimpleNamespace
import sqlite3

import pytest

from research import transfer as t
from research import transfer_tables as tables
from research.transfer_score import full_hash, score


def test_immutability_guard(tmp_path, monkeypatch):
    monkeypatch.setattr(t, "verify", lambda: None)
    monkeypatch.setattr(t, "RUN", tmp_path)
    monkeypatch.setattr(t, "STUDY", tmp_path)
    path = tmp_path / "audit.json"
    t.save(path, [dict(key="x", answerable=True, error="timeout")])
    (tmp_path / "audit.sha256").write_text(t.digest(path))
    with pytest.raises(ValueError, match="x"):
        t.validated([SimpleNamespace(key="x", gold="select 1")])
    t.save(path, [])
    with pytest.raises(ValueError, match="Unapproved"):
        t.validated([])


def test_abstention_and_null_rows(tmp_path):
    path = tmp_path / "test.db"
    sqlite3.connect(path).close()
    case = SimpleNamespace(key="one", db=path)
    post = lambda_sql
    process = lambda_result
    ref = (t.answer_hash(process([(None,)])), full_hash([(None,)]), True, 1)

    def outcome(sql, reference=ref):
        pred = dict(key=case.key, model="gpt-6-luna", sql=sql)
        return score(case, pred, reference, post, process)

    assert outcome("SELECT NULL") == ("correct_sql", True)
    assert outcome(None) == ("missed", False)
    assert outcome(None, None) == ("correct_abstention", False)
    assert outcome("SELECT 1", None) == ("unanswerable_attempt", False)
    assert outcome("DROP TABLE x") == ("sql_error", False)
    assert outcome("SELECT 1") == ("wrong_result", False)


def lambda_sql(sql, current_time):
    assert current_time == "2105-12-31 23:59:00"
    return sql


def lambda_result(rows):
    return str(sorted(map(str, rows[:100])))


def test_f1_and_reliability():
    def row(status, answer):
        return dict(
            status=status,
            answerable=str(answer),
            elapsed_s=1,
            usd="0.1",
            input=1,
            output=1,
            linked=0,
            full_match=int(status == "correct_sql"),
            null_only="0",
        )

    s = tables.metrics(
        [
            row("correct_sql", 1),
            row("missed", 1),
            row("wrong_result", 1),
            row("unanswerable_attempt", 0),
            row("correct_abstention", 0),
        ]
    )
    assert s["f1_ans"] == 66.6667 and s["f1_exec"] == 33.3333
    assert s["rs0"] == 40 and s["rs10"] == -360
    assert s["coverage_pct"] == 60


def test_paired_resampling():
    a = [
        dict(ordinal=str(i), family=str(i // 2), status="wrong_result")
        for i in range(6)
    ]
    b = [dict(r, status="correct_sql") for r in a]
    assert tables.cluster_ci(a, b, draws=100) == (100, 100)
    with pytest.raises(ValueError, match="Unpaired"):
        tables.cluster_ci(a, b[::-1], draws=100)


def test_incomplete_study_rejected():
    with pytest.raises(ValueError, match="Incomplete"):
        tables.tables((",".join(tables.COLUMNS) + "\n").encode())


@pytest.mark.integration
def test_official_benchmark_contract():
    if not (t.DATA / "evaluate.py").exists():
        pytest.skip("original EHRSQL files unavailable")
    t.verify()
    post, process = t.scorer()
    assert t.CLOCK in post("SELECT current_time")
    assert process([(1,)] * 100 + [(2,)]) == process([(1,)] * 100)
    assert full_hash([(1,)] * 100 + [(2,)]) != full_hash([(1,)] * 100)
    items, groups = t.load()
    assert len(items) == 3578 and len(groups) == 2402
    for db, (n, ans, shared, fams) in tables.SPLITS.items():
        q = [c for c in items if c.dataset == db]
        tags = [groups[c.key] for c in q if c.gold]
        assert (
            len(q),
            len(tags),
            sum(shared_flag for _, shared_flag in tags),
            len(set(tags)),
        ) == (n, ans, shared, fams)
