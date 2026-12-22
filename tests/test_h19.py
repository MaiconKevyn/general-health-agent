import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import h19

RANKED = """WITH totals AS (SELECT region, COUNT(*) AS qty FROM visits GROUP BY region),
top AS (SELECT region, DENSE_RANK() OVER (ORDER BY qty DESC) AS pos FROM totals)
SELECT region FROM top WHERE pos=1 ORDER BY region"""
QUESTION = "Which regions lead and how many visits?"


def job(sql=RANKED, dialect="SQLite"):
    return h19.prepare_job(
        draft=sql,
        dialect=dialect,
        question=QUESTION,
        ddl="",
        entries={"tags.name": {"documented": "full name", "observed": "sensitive"}},
        columns={"tags": ["id", "name", "short_title"]},
    )


def review(**overrides):
    return dict(
        dict(
            expected_roles=["dimension", "measure"],
            choice=1,
            quote="how many visits",
            source="question",
            conflict="missing_measure",
        ),
        **overrides,
    )


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
@pytest.mark.parametrize("forward", [True, False])
def test_metric_keeps_ties_and_order(dialect, forward):
    j = job(
        RANKED if forward else RANKED.replace("region, DENSE", "region, qty, DENSE"),
        dialect,
    )
    assert j["choices"][0]["after"]["hint"] == "measure"
    res = h19.decide(review(), j, h19.route(**j))
    assert res["decision"] == "repaired"
    db = sqlite3.connect(":memory:")
    try:
        db.executescript(
            "CREATE TABLE visits(region); INSERT INTO visits VALUES ('b'),('a'),('a'),('b'),('c');"
        )
        assert db.execute(res["sql"]).fetchall() == [("a", 2), ("b", 2)]
    finally:
        db.close()


@pytest.mark.parametrize(
    "change",
    [
        {"choice": True},
        {"source": "documented"},
        {"quote": "invented"},
        {"conflict": "extra_field"},
        {"expected_roles": ["dimension"]},
        {"expected_roles": ["dimension", "unit"]},
        {"sql": "select 42"},
    ],
)
def test_unsafe_edits_rejected(change):
    assert h19.decide(review(**change), job(), "review")["sql"] == RANKED


@pytest.mark.parametrize(
    "sql",
    [
        None,
        "SELECT DISTINCT a,b FROM t",
        "SELECT a,b FROM t ORDER BY 2",
        "SELECT a,b FROM t GROUP BY 1,2",
        "SELECT * FROM t",
        "SELECT a,b FROM t UNION SELECT a,b FROM u",
        "SELECT a,b FROM t GROUP BY ALL",
        "SELECT a,b FROM t ORDER BY ALL",
        "SELECT a AS k FROM t ORDER BY k",
        "DELETE FROM t",
    ],
)
def test_protected(sql):
    j = job(sql, "DuckDB")
    assert h19.predict(None, "unused", **j)["sql"] == sql


def test_drop_and_alias_safety():
    j = job("SELECT unit, SUM(v) AS amount FROM t GROUP BY unit ORDER BY amount")
    assert [c["position"] for c in j["choices"]] == [1]
    assert "GROUP BY unit ORDER BY amount" in j["choices"][0]["sql"]
    assert not job("SELECT SUM(v) FROM t")["choices"]
    assert (
        job("SELECT category FROM t GROUP BY category ORDER BY COUNT(*) DESC")[
            "choices"
        ][0]["kind"]
        == "append"
    )


def test_swap_uses_schema_and_limits_payload():
    j = job("SELECT t.id FROM tags t WHERE t.id>0")
    client = Mock()
    create = client.chat.completions.create
    response = create.return_value
    message = Mock(finish_reason="stop")
    message.message.content = json.dumps(
        review(expected_roles=["label"], conflict="representation")
    )
    response.choices = [message]
    result = h19.predict(client, "fake", **j)
    assert result["issue"] == "swap" and "WHERE t.id > 0" in result["sql"]
    body = create.call_args.kwargs
    assert body["store"] is False
    payload = json.loads(body["messages"][1]["content"])
    assert "sql" not in payload["alternatives"][0]
    assert payload["evidence"] == {"tags.name": {"documented": "full name"}}
    assert not job("SELECT t.id FROM tags t GROUP BY t.id")["choices"]
    with pytest.raises(TypeError):
        h19.prepare_job(**j, gold="ref")


def test_h19_tables():
    from research import h19_tables as t

    metrics, comparisons, usage, decisions, issues, routes, evidence, overall = (
        t.verify()
    )
    assert sum(x["selected"] for x in evidence) == sum(x["changed"] for x in decisions)
    assert sum(x["n"] for x in metrics if x["arm"] == "h19") == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h14" for x in primary)
    assert (
        sum(x["calls"] for x in usage)
        == sum(x["total"] for x in routes if x["route"] in h19.ACTIVE)
        == 197
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for arm in ("h10", "h14", "h18"):
            for key in ("gains", "losses"):
                assert sum(x[key + "_vs_" + arm] for x in table) == sum(
                    x[key] for x in comparisons if x["control"] == arm
                )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["input"] = "42"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)

    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["route"] == "review")["drop"] = "7"
    with pytest.raises(ValueError, match="Invalid structural profile"):
        t.combine(pairs)


def test_layer_after_h14(tmp_path, monkeypatch):
    db = tmp_path / "visits.sqlite"
    conn = sqlite3.connect(db)
    try:
        conn.executescript(
            "CREATE TABLE visits(region TEXT); INSERT INTO visits VALUES ('a'),('a'),('b');"
        )
    finally:
        conn.close()
    initial = dict(
        sql=RANKED,
        decision="kept",
        review={},
        rows=[["a"]],
        provenance={},
        status="executed",
    )
    monkeypatch.setattr(h19.h14, "prepare", lambda *args: lambda q, clock: initial)
    client = Mock()
    message = Mock(finish_reason="stop")
    message.message.content = json.dumps(review())
    client.chat.completions.create.return_value.choices = [message]
    ask = h19.prepare(client, "fake", db, tmp_path)
    result = ask(QUESTION)
    assert result["variant"] == "h19" and result["h14_sql"] == RANKED
    assert list(result["rows"][0]) == ["a", 2]
    assert initial["sql"] == RANKED and initial["rows"] == [["a"]]
    initial.update(sql=None, rows=[], status="abstained")
    assert ask(QUESTION)["status"] == "abstained"
    client.chat.completions.create.assert_called_once()


def test_offline_options_count_questions_once():
    from research import h19_diagnosis as diag
    from research import h19_tables as t

    hit = next(iter(t.old.HITS))
    trials = [
        dict(dataset="spider", trials=row) for row in ([hit, hit], ["sql_error"], [])
    ]
    sample = next(row for row in diag.summarize(trials) if row["dataset"] == "spider")
    assert sample == dict(
        dataset="spider",
        misses=3,
        with_options=2,
        trials=3,
        failures=1,
        matches=2,
        questions_matched=1,
    )
