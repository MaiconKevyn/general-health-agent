"""No SIH records, provider, API key or private benchmark needed."""

import json
from types import SimpleNamespace

import pytest

from healthbench import combined, grounding
from healthbench.agent import SYSTEM
from healthbench.linking.context import ContextBuilder
from research import sihrd9 as sih
from research.sihrd9_score import execute, measures, bill


def test_only_dialect_changes():
    sent = []

    def send(**kw):
        sent.append(kw)
        return SimpleNamespace(
            model=sih.MODEL,
            id="fake",
            usage=None,
            service_tier=None,
            choices=[
                SimpleNamespace(
                    finish_reason="stop",
                    message=SimpleNamespace(content='{"sql":null}'),
                )
            ],
        )

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=send))
    )
    result = combined.predict(
        sih.dialect_client(client), sih.MODEL, "CREATE TABLE t(i INT)", "SQLite?"
    )
    assert result["sql"] is None
    assert len(sent) == 1 and sent[0]["store"] is False
    system, user = sent[0]["messages"]
    assert system["content"] == (SYSTEM + combined.INSTRUCTIONS).replace(
        "SQLite", "DuckDB"
    )
    assert json.loads(user["content"]) == {
        "schema": "CREATE TABLE t(i INT)",
        "question": "SQLite?",
    }


def test_duckdb_adapter(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    db_path = tmp_path / "toy.duckdb"
    catalog = tmp_path / "lookups.sqlite"
    with duckdb.connect(str(db_path)) as db:
        db.execute(
            "create table colors(hue VARCHAR); insert into colors values ('BLUE')"
        )
        db.execute(
            "create table events(tag VARCHAR); insert into events values ('restricted')"
        )
        db.execute("create table staging(x INT)")
    with sih.connect(db_path) as db:
        ddl = sih.catalog(db, catalog, {"colors", "events"}, {"colors"})
        assert "staging" not in ddl and "restricted" not in ddl
        builder = ContextBuilder.from_database(catalog)
        assert builder.build("restricted") is None
        assert builder.build("blue")["candidate_database_values"][0]["values"] == [
            "BLUE"
        ]
        query = "select hue from colors where hue='blue'"
        sql, trace = grounding.validate_sql(catalog, query)
        assert trace["status"] == "changed" and "'BLUE'" in sql
        assert db.execute(sql).fetchall() == [("BLUE",)]
        with pytest.raises(ValueError):
            sih.catalog(db, catalog, {"events"}, {"colors"})


def test_read_only_scoped_execution(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "toy.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute("create table sexo(i int); insert into sexo values(2)")
        db.execute("create table staging(i int)")
    with sih.connect(path) as db:
        assert execute(db, "with a as (select i from sexo) select i from a") == [(2,)]
        for sql in [
            "drop table sexo",
            "select 1; select 2",
            "select * from staging",
            "select * from duckdb_tables()",
            "select * from information_schema.tables",
            "select * from (select * from staging) t",
        ]:
            with pytest.raises((ValueError, duckdb.Error)):
                execute(db, sql)
        assert db.execute(
            "select current_setting('enable_external_access')"
        ).fetchone() == (False,)


def test_shared_generation_and_pairs():
    rows = []
    for level in sih.LEVELS:
        for pre, post, ref in [
            ("exato", "mismatch", False),
            ("mismatch", "superset", True),
            ("abstained", "abstained", True),
            ("timeout", "timeout", False),
            ("series", "series", False),
        ]:
            rows.append(
                dict(
                    level=level,
                    c3=dict(status=pre, cm=0.5),
                    d1=dict(status=post, cm=0.5),
                    changed=pre != post,
                    specialist=[ref] * 3,
                )
            )
    before, after = measures(rows)[-2:]
    assert before["accepted"] == after["accepted"] == 8
    assert after["n"] == 20 and after["executed"] == 12
    assert after["gains"] == after["losses"] == 4
    assert after["only_general"] == after["only_specialist"] == 4
    assert after["failed"] == after["abstained"] == 4
    assert after["specialist_3runs"] == 24
    assert after["cm_pct"] == "50.000000"


def test_ledger():
    usage = dict(
        prompt_tokens=100,
        completion_tokens=10,
        prompt_tokens_details=dict(cached_tokens=20, cache_write_tokens=40),
    )
    assert bill(dict(usage=usage, elapsed_s=1))["usd"] == "0.000014200"


def test_series_is_separate_and_scoped(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "toy.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute("CREATE TABLE staging(x INT)")
    with sih.connect(path) as db:
        for function in ["range(1,4)", "generate_series(1,3)"]:
            sql = f"SELECT * FROM {function}"
            with pytest.raises(ValueError, match="Table function"):
                execute(db, sql)
            assert execute(db, sql, series=True) == [(1,), (2,), (3,)]
        for sql in [
            "select * from duckdb_tables()",
            "select * from main.range(3)",
            "select * from range(2),staging",
        ]:
            with pytest.raises(ValueError):
                execute(db, sql, series=True)


def test_frozen_sihrd9_results():
    import csv
    from decimal import Decimal

    def load(name):
        with (sih.STUDY / name).open() as f:
            return list(csv.DictReader(f))

    reference = load("specialist_r1.csv")
    for filename, accepted, exact in [
        ("metrics.csv", 246, 244),
        ("series.csv", 252, 250),
    ]:
        rows = load(filename)
        assert len(rows) == 10
        for arm in ("c3", "d1"):
            subset = [row for row in rows if row["variant"] == arm]
            assert [row["level"] for row in subset] == [*sih.LEVELS, "total"]
            for r, ref in zip(subset, reference, strict=True):
                assert r["level"] == ref["level"] and r["n"] == ref["n"]
                assert r["specialist_r1"] == ref["accepted"]
                assert int(r["accepted"]) == sum(
                    int(r[k]) for k in ("exact", "superset", "series")
                )
                assert int(r["n"]) == sum(
                    int(r[k]) for k in ("executed", "abstained", "failed")
                )
                assert int(r["accepted"]) - int(r["specialist_r1"]) == int(
                    r["only_general"]
                ) - int(r["only_specialist"])
                assert r["changed"] == r["gains"] == r["losses"] == "0"
            total = subset[-1]
            for k in set(total) - {"variant", "level", "cm_pct"}:
                assert int(total[k]) == sum(int(r[k]) for r in subset[:-1])
            assert int(total["accepted"]) == accepted and int(total["exact"]) == exact
            assert round(float(total["cm_pct"]), 2) == 40.43
    info = sih.read(sih.STUDY / "summary.json")
    assert info["distinct_ids"] == sum(info["statuses"].values()) == 400
    # The single-call cost function caps context per request, not across 400 calls.
    assert info["cached"] == info["long_write"] == 0
    total = (
        100 * (info["input"] - info["written"])
        + 125 * info["written"]
        + 500 * info["output"]
    )
    assert Decimal(total).scaleb(-9) == Decimal(info["usd"])
