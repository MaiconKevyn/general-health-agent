from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace

import pytest

from research import h21, h21_local as local
from research.ablation_runner import store


def case(reverse=False):
    return dict(
        base="select count(*) from items",
        other="select count(distinct city) from items",
        question="How many different cities are listed?",
        clock=None,
        dialect="SQLite",
        reverse=reverse,
    )


def compare(pair, db):
    return local.compare(
        pair["base"],
        pair["other"],
        pair["dialect"],
        {
            "items.city": {
                "declared": "TEXT",
                "documented": "private",
                "inferred": "hint",
            }
        },
        lambda sql: db.execute(sql).fetchall(),
    )


@pytest.mark.parametrize("reverse", [True, False])
def test_blind_selection_preserves_exact_sql(reverse):
    p = case(reverse)
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("create table items(city text)")
        db.executemany("insert into items values (?)", [("secret",)] * 2)
        check = compare(p, db)
    assert check["route"] == "review"

    def create(**kwargs):
        assert not kwargs["store"]
        message = kwargs["messages"][1]["content"]
        assert all(
            s not in message
            for s in (
                "secret",
                "private",
                "hint",
                "reverse",
                "base",
                "variant",
                "gold",
                "status",
                "H.14",
                "D.1",
            )
        )
        payload = json.loads(message)
        other = "A" if reverse else "B"
        assert payload[other]["sql"] == p["other"]
        assert payload[other]["schema"] == {"items.city": "TEXT"}
        answer = dict(choice=other, issue="aggregation", quote="different cities")
        return store.response(dict(store.simulated(kwargs), content=json.dumps(answer)))

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    result = h21.select(p, check, client, "simulation")
    assert result["changed"] and result["sql"] == p["other"]


def test_abstain_errors_tie_and_invalid_citation():
    p = case()
    for a, b in [(None, p["other"]), (p["base"], None), (p["base"], p["base"])]:
        check = local.compare(a, b, "SQLite", {}, None)
        assert h21.select(dict(p, base=a, other=b), check, None, None)["sql"] == a
    with closing(sqlite3.connect(":memory:")) as db:
        assert compare(p, db)["route"] == "other_error"
        assert compare(dict(p, other="SELECT 1"), db)["route"] == "base_error"
    for ans in (
        {},
        dict(choice="tie", issue="none", quote=""),
        dict(choice="B", issue="aggregation", quote="made up"),
        dict(choice="B", issue="join", quote="cities"),
        dict(choice="B", issue="aggregation", quote="cities", sql="SELECT 42"),
    ):
        assert (
            h21.decide(p, dict(route="review", differences=["aggregation"]), ans)["sql"]
            == p["base"]
        )


def test_multiplicity_and_explicit_order():
    def gate(a, b):
        return local.compare(
            a, b, "SQLite", {}, lambda s: [(1,), (2,)] if s == a else [(2,), (1,)]
        )

    assert gate("SELECT x FROM t", "SELECT x FROM u")["route"] == "equal"
    assert gate("SELECT x FROM t ORDER BY x", "SELECT x FROM u")["route"] == "review"
    assert (
        local.compare(
            "SELECT x FROM t",
            "SELECT DISTINCT x FROM t",
            "SQLite",
            {},
            lambda s: [(1,)] if "DISTINCT" in s else [(1,), (1,)],
        )["route"]
        == "review"
    )


def test_second_schema_duckdb():
    duckdb = pytest.importorskip("duckdb")
    with duckdb.connect() as db:
        db.execute("CREATE TABLE visits AS SELECT * FROM (VALUES (1),(2)) AS x(n)")
        p = dict(
            case(),
            dialect="DuckDB",
            base="select n from visits",
            other="select n from visits where n>1",
        )
        check = compare(p, db)
        assert check["route"] == "review" and "filter" in check["differences"]
        assert [x["cardinality"] for x in check["signals"]] == ["multiple", "single"]


def test_offline_journal_seal_and_resume(tmp_path, monkeypatch):
    from research import h21_sample, parallel_r1

    cfg = dict(model="simulation", max_calls=2)
    stages = {
        str(i): dict(pair=case(i % 2 == 1), check=dict(route="identical"))
        for i in range(600)
    }
    for i in ("0", "1"):
        stages[i]["check"] = dict(
            route="review",
            differences=["aggregation"],
            signals=[dict(schema={}, ordered=False, cardinality="single")] * 2,
        )
    with store.journal(tmp_path, cfg) as log, parallel_r1.shared(log):
        h21_sample.collect(log, stages, None)
        assert log.count("call") == log.count("attempt") == 2
        assert log.get("prediction", "0")["decision"] == "tie"

    def unexpected(*args):
        raise AssertionError("Attempted to recompute a sealed decision")

    monkeypatch.setattr(h21, "select", unexpected)
    with store.journal(tmp_path, cfg) as log, parallel_r1.shared(log):
        h21_sample.collect(log, stages, None)
        log.check_seal("generation")
        assert log.count("call") == 2
        stages["0"]["pair"]["question"] = "new input"
        with pytest.raises(ValueError, match="Stale checkpoint"):
            h21_sample.collect(log, stages, None)


def test_schema_independent_entry_point_with_local_equal_results(tmp_path):
    from healthbench import database

    path = tmp_path / "example.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE metrics(v INTEGER)")
        db.execute("INSERT INTO metrics VALUES (4)")
        db.commit()
    result = h21.choose_sql(
        question="How many measurements?",
        base_sql="SELECT count(*) FROM metrics",
        alternative_sql="SELECT count(v) FROM metrics",
        dialect="SQLite",
        declared={"metrics.v": "INTEGER"},
        execute=lambda sql: database.execute(path, sql),
        client=None,
        model="unused",
    )
    assert (
        result["route"] == "equal" and result["sql"] == "SELECT count(*) FROM metrics"
    )
