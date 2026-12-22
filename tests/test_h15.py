from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import h15

FACTS = {
    k: dict(declared=kind)
    for k, kind in (
        ("sales.owner_id", "INT"),
        ("sales.cost", "REAL"),
        ("sales.code", "TEXT"),
        ("owners.id", "INT"),
    )
}
GRAPH = dict(
    grain={"sales.owner_id": {"pattern": "repeated", "scope": "prefix"}},
    edges=[
        dict(
            left="sales.owner_id",
            right="owners.id",
            kind="declared_lookup",
            scope="snapshot",
            support="10-99",
        )
    ],
)


def job(sql, dialect="SQLite", **extra):
    return h15.prepare_job(
        dict(
            draft=sql,
            question="How many different owners?",
            ddl="schema",
            dialect=dialect,
            entries={},
            evidence={},
            reference_time=None,
            **extra,
        ),
        FACTS,
        GRAPH,
    )


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
def test_aggregate_and_grain(dialect):
    sql = "SELECT owner_id, SUM(cost) AS amount FROM sales WHERE cost > 0 GROUP BY owner_id,code LIMIT 3"
    j = job(sql, dialect)
    assert j["trigger"] == "mixed"
    options = j["choices"]
    assert any(c["after"] == "AVG(cost)" and c["kind"] == "aggregate" for c in options)
    assert any(
        c["after"] == "GROUP BY owner_id" and c["kind"] == "grain" for c in options
    )
    for c in options:
        assert (
            "WHERE cost > 0" in c["sql"]
            and c["sql"].endswith("LIMIT 3")
            and " AS amount" in c["sql"]
        )
    assert any(
        c["part"] == "group"
        for c in job("SELECT owner_id, SUM(cost) FROM sales", dialect)["choices"]
    )
    opts = job("SELECT count(code) FROM sales", dialect)["choices"]
    assert not any(c["after"].startswith(("AVG", "SUM")) for c in opts)


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
def test_join_keys_and_cardinality(dialect):
    sql = "SELECT o.id FROM owners o INNER JOIN sales s ON o.id=s.code WHERE o.id > 0"
    j = job(sql, dialect)
    options = j["choices"]
    assert any("LEFT JOIN" in c["after"] for c in options)
    assert any(c["after"] == '"o"."id" = "s"."owner_id"' for c in options)
    assert all("WHERE o.id > 0" in c["sql"] for c in options)
    complex_join = job(sql.replace(" WHERE", " AND s.cost>0 WHERE"), dialect)
    assert not any(c["part"] == "on" for c in complex_join["choices"])


def test_guard_and_cte():
    j = job("WITH s AS (SELECT count(*) AS n FROM sales) SELECT n FROM s")
    assert j["choices"] and j["choices"][0]["scope"] == 0
    assert all("FROM s" in c["sql"] for c in j["choices"])
    review = dict(choice=1, quote="different owners", source="question")
    assert h15.decide(review, j, j["trigger"])["decision"] == "repaired"
    for bad in (
        dict(quote="invented"),
        dict(choice=True),
        dict(choice=99),
        dict(source="documented"),
        dict(sql="SELECT 1"),
    ):
        assert h15.decide(dict(review, **bad), j, j["trigger"])["sql"] == j["draft"]
    with pytest.raises(ValueError):
        job("SELECT 1", gold="not allowed")


@pytest.mark.parametrize(
    "sql",
    [
        None,
        "SELECT 1",
        "SELECT 1; DELETE FROM sales",
        "SELECT SUM(cost) OVER () FROM sales",
    ],
)
def test_no_review(sql):
    result = h15.predict(None, "model", **job(sql))
    assert result["decision"] == "skipped" and result["sql"] == sql


def test_end_to_end_distinct(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE sales(owner_id INTEGER)")
        db.executemany("INSERT INTO sales VALUES(?)", [(i % 5,) for i in range(20)])
        db.commit()
    monkeypatch.setattr(
        h15.induction,
        "describe",
        lambda *_: {"descriptions": {"c0": "Owner identifier"}},
    )
    client = Mock()
    create = client.chat.completions.create

    def response(payload):
        res = Mock()
        res.choices = [Mock(finish_reason="stop")]
        res.choices[0].message.content = json.dumps(payload)
        return res

    create.side_effect = [
        response({"sql": "SELECT count(*) FROM sales"}),
        response(dict(choice=1, source="question", quote="different owners")),
    ]
    result = h15.prepare(client, "model", path, tmp_path / "cache")(
        "How many different owners?"
    )
    assert result["h14_sql"] == "SELECT count(*) FROM sales"
    assert result["rows"] == [(5,)] and result["decision"] == "repaired"
    assert create.call_count == 2
    request = create.call_args.kwargs
    assert not request["store"]
    payload = json.loads(request["messages"][1]["content"])
    assert set(payload) == {
        "question",
        "draft",
        "dialect",
        "reference_time",
        "entries",
        "relations",
        "schema",
        "alternatives",
    }
    assert all("sql" not in c for c in payload["alternatives"])


def test_h15_tables():
    from research import h15_tables as t

    metrics, comparisons, usage, decisions, issues, routes, evidence = t.verify()
    assert sum(x["selected"] for x in evidence) == sum(x["changed"] for x in decisions)
    assert sum(x["n"] for x in metrics if x["arm"] == "h15") == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h14" for x in primary)
    assert (
        sum(x["calls"] for x in usage)
        == sum(x["total"] for x in routes if x["route"] in h15.ACTIVE)
        == 453
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for arm in ("h10", "h14"):
            for key in ("gains", "losses"):
                assert sum(x[key + "_vs_" + arm] for x in table) == sum(
                    x[key] for x in comparisons if x["control"] == arm
                )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["input"] = "42"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)

    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["route"] == "join")["join"] = "0"
    with pytest.raises(ValueError, match="Invalid structural profile"):
        t.combine(pairs)


def test_replay_separates_trials_and_questions():
    from research.h15_diagnosis import summarize

    data = [
        dict(dataset="example", trials=trials)
        for trials in (
            [
                ["join", "correct_sql"],
                ["join", "correct_sql"],
                ["grain", "correct_sql"],
            ],
            [["aggregate", "wrong_result"], ["grain", "sql_error"]],
            [],
        )
    ]
    assert summarize(data) == [
        dict(
            dataset="example",
            misses=3,
            with_options=2,
            trials=5,
            execution_failures=1,
            matching_trials=3,
            any_match=1,
            aggregate=0,
            grain=1,
            join=1,
        )
    ]
