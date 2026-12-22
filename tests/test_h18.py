import json
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest

from healthbench import database, h14, h18
from healthbench.linking import fanout


@pytest.fixture()
def shop(tmp_path):
    path = tmp_path / "shop.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
        CREATE TABLE sales(id INTEGER,amount INTEGER);
        CREATE TABLE lines(sid INTEGER,category TEXT);
        INSERT INTO sales VALUES(1,8),(2,8),(3,27);
        INSERT INTO lines VALUES(1,'private_a'),(1,'private_b'),(2,'private_a');
        """)
    return path


JOIN = " FROM sales s JOIN lines l ON s.id = l.sid"


def job(shop, projection="COUNT(*)", tail=""):
    return h18.prepare_job(
        draft="SELECT " + projection + JOIN + tail,
        dialect="SQLite",
        question="How many sales have lines?",
        ddl=database.schema(shop),
        execute=h18.sqlite_reader(shop),
    )


def test_after_filters_within_group(shop):
    assert job(shop, tail=" WHERE l.category='private_b'")["trigger"] == "clear"
    assert job(shop, tail=" GROUP BY l.category")["trigger"] == "clear"
    assert job(shop, "s.id,l.category")["trigger"] == "clear"
    assert job(shop, "s.id")["trigger"] == "review"
    assert job(shop, "COUNT(DISTINCT s.id)")["trigger"] == "ineligible"
    assert job(shop, "s.amount")["choices"][0]["repeated"] == ["s"]
    j = job(shop, "SUM(s.amount)")
    assert database.execute(shop, j["draft"]) == [(24,)]
    assert [x["kind"] for x in j["choices"]] == ["exists"]
    assert database.execute(shop, j["choices"][0]["sql"]) == [(16,)]


def test_local_evidence_and_choice_guard(shop):
    j = job(shop)
    assert {o["kind"] for o in j["choices"]} == {"exists", "entity"}
    for option in j["choices"]:
        assert database.execute(shop, option["sql"]) == [(2,)]
    for review in [
        dict(choice=1, source="question", quote="unknown"),
        dict(choice=999, source="question", quote="sales"),
        dict(choice=True, source="question", quote="sales"),
        dict(choice=1, source="question", quote="sales", sql="SELECT 8"),
    ]:
        assert h18.decide(review, j, "review")["sql"] == j["draft"]
    with pytest.raises(ValueError):
        h18.route(**dict(j, choices=[]))
    client = Mock()
    res = client.chat.completions.create.return_value
    res.choices = [Mock(finish_reason="stop")]
    res.choices[0].message.content = json.dumps(
        dict(choice=1, source="question", quote="sales")
    )
    result = h18.predict(client, "model", **j)
    assert result["decision"] == "repaired"
    kw = client.chat.completions.create.call_args.kwargs
    payload = json.loads(kw["messages"][1]["content"])
    assert not kw["store"] and "private_a" not in str(payload)
    assert set(payload) == {"dialect", "question", "draft", "schema", "alternatives"}
    assert all("sql" not in a for a in payload["alternatives"])


def test_timeout_outer_and_no_call(shop):
    def fail(*_):
        raise TimeoutError

    sql = "SELECT COUNT(*)" + JOIN
    j = h18.prepare_job(draft=sql, dialect="SQLite", ddl="", question="", execute=fail)
    assert j["trigger"] == "inconclusive" and j["stats"]["failures"] == 1
    assert h18.predict(None, "model", **j)["sql"] == sql
    for rejected in (
        None,
        "DROP TABLE sales",
        "SELECT 1; SELECT 2",
        "SELECT 1",
        sql + " HAVING count(*)>0",
    ):
        assert not fanout.inspect(rejected, "SQLite", None)[1]
    route, edits, stats = fanout.inspect(
        "SELECT COUNT(*)" + JOIN.replace("JOIN", "LEFT JOIN"),
        "SQLite",
        h18.sqlite_reader(shop),
    )
    assert route == "no_edit" and not edits and stats["positive"] == 1


def test_dialect_and_independent_scopes():
    sql = "SELECT SUM(a.total) FROM invoices a JOIN parts b ON a.ref=b.ref"

    def run(query, t):
        assert "ROW_NUMBER()" in query and "COUNT(DISTINCT" in query and t <= 2
        return [(1, 0)]

    route, edits, stats = fanout.inspect(" UNION ALL ".join([sql] * 5), "DuckDB", run)
    assert route == "review" and stats["probes"] == 3
    assert len(edits) == 3 and edits[0]["sql"].count("EXISTS") == 1


def test_sqlite_pipeline_preserves_baseline(shop, monkeypatch):
    client = Mock()
    res = client.chat.completions.create.return_value
    res.choices = [Mock(finish_reason="stop")]
    res.choices[0].message.content = json.dumps(
        dict(choice=1, source="question", quote="sales")
    )
    previous = dict(
        sql="SELECT COUNT(*)" + JOIN, rows=[(3,)], decision="skipped", review={}
    )
    monkeypatch.setattr(h14, "prepare", lambda *_: lambda *_: previous)
    ask = h18.prepare(client, "model", shop, shop.parent / "cache")
    result = ask("How many sales have lines?")
    assert result["rows"] == [(2,)] and previous["rows"] == [(3,)]
    assert result["h14_sql"] == previous["sql"]


def test_h18_tables():
    from research import h18_tables as t

    (
        metrics,
        comparisons,
        usage,
        decisions,
        issues,
        routes,
        evidence,
        probes,
        overall,
    ) = t.verify()
    assert sum(x["selected"] for x in evidence) == sum(x["changed"] for x in decisions)
    assert sum(x["n"] for x in metrics if x["arm"] == "h18") == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h14" for x in primary)
    assert (
        sum(x["calls"] for x in usage)
        == sum(x["total"] for x in routes if x["route"] in h18.ACTIVE)
        == sum(x["reviewed"] for x in probes)
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for arm in ("h10", "h14", "h17"):
            for key in ("gains", "losses"):
                assert sum(x[key + "_vs_" + arm] for x in table) == sum(
                    x[key] for x in comparisons if x["control"] == arm
                )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["input"] = "42"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)

    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["route"] == "review")["positive"] = "0"
    with pytest.raises(ValueError, match="Invalid probe ledger"):
        t.combine(pairs)
    assert sum(x["probes"] for x in probes) == sum(int(r["probes"]) for r in pairs)
    ref = next(x["accepted"] for x in overall if x["arm"] == "h18")
    assert all(x["accepted"] + x["h18_gains"] - x["h18_losses"] == ref for x in overall)


def test_diagnosis_distinguishes_queries_from_questions():
    from research import h18_diagnosis as diagnosis

    records = [
        dict(dataset="spider", trials=["correct_sql", "correct_sql"]),
        dict(dataset="spider", trials=["wrong_result", "sql_error"]),
        dict(dataset="spider", trials=[]),
    ]
    row = next(r for r in diagnosis.summarize(records) if r["dataset"] == "spider")
    assert row == dict(
        dataset="spider",
        misses=3,
        with_options=2,
        trials=4,
        failures=1,
        matches=2,
        questions_matched=1,
    )


def test_diagnosis_coverage_matches_frozen_options():
    from research import h18_tables as t

    raw = t.rows(t.STUDY / "paired.csv")
    paired = t.combine(raw)
    audit = t.rows(t.STUDY / "diagnosis.csv")
    assert [row["dataset"] for row in audit] == list(t.old.EXPECTED)
    for row in audit:
        counts = [
            sum(int(x[k]) for k in t.FAMILIES)
            for r, x in zip(paired, raw, strict=True)
            if r["dataset"] == row["dataset"]
            and int(r["answerable"])
            and r["h14"] not in t.old.HITS
        ]
        assert int(row["misses"]) == len(counts)
        assert int(row["with_options"]) == sum(n > 0 for n in counts)
        assert int(row["trials"]) == sum(counts)
        assert (
            0
            <= int(row["questions_matched"])
            <= int(row["matches"])
            <= sum(counts) - int(row["failures"])
        )
