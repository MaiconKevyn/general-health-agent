import sqlite3

import pytest

from healthbench.adapters import QueryError
from healthbench.adapters.duckdb import DuckDB
from healthbench.adapters.sqlite import SQLite
from healthbench.agent import prepare
from healthbench.components import spelling
from healthbench.components.values import ValueLinker, vocabulary
from healthbench.config import PRESETS


def test_sqlite_is_read_only_and_bounded(path, table):
    db = SQLite(path)
    before = db.fingerprint()
    assert db.names == {table: ["region", "opened", "amount"]}
    assert db.execute(f"SELECT COUNT(*) FROM {table}") == [(3,)]
    with pytest.raises(QueryError):
        db.execute(f"SELECT missing FROM {table}")
    for sql in (
        f"DELETE FROM {table}",
        "PRAGMA user_version",
        "SELECT 1; SELECT 2",
        "ATTACH 'x' AS y",
        "SELECT * FROM sqlite_schema",
    ):
        with pytest.raises((ValueError, sqlite3.Error)) as error:
            db.execute(sql)
        assert not isinstance(error.value, QueryError), sql
    endless = "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM t) "
    with pytest.raises(sqlite3.Error, match="interrupted"):
        db.execute(endless + "SELECT COUNT(*) FROM t", timeout=0.1)
    assert db.fingerprint() == before


def test_pending_writes_are_refused(path):
    db = SQLite(path)
    stamp = db.stamp()
    wal = path.with_name(path.name + "-wal")
    wal.touch()
    assert db.stamp() == stamp
    wal.write_bytes(b"x")
    with pytest.raises(ValueError, match="static"):
        db.fingerprint()


@pytest.fixture
def duck(tmp_path):
    duckdb = pytest.importorskip("duckdb")
    path = tmp_path / "toy.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute(
            "CREATE TABLE colors(hue VARCHAR); INSERT INTO colors VALUES('BLUE')"
        )
        db.execute(
            "CREATE TABLE events(tag VARCHAR); INSERT INTO events VALUES('hidden')"
        )
        db.execute("CREATE TABLE staging(x INT)")
    db = DuckDB(path, {"colors", "events"}, {"colors"}, tmp_path / "private")
    yield db
    db.close()


def test_duckdb_exposes_values_only_from_public_tables(duck):
    assert "events" in duck.ddl
    assert "staging" not in duck.ddl and "hidden" not in duck.ddl
    with SQLite(duck.lookup).connect() as db:
        linker = ValueLinker(vocabulary(db))
    assert linker.evidence("hidden") is None
    assert linker.evidence("blue")["candidate_database_values"][0]["values"] == ["BLUE"]
    sql, trace = spelling.validate_sql(
        duck.lookup, "SELECT hue FROM colors WHERE hue='blue'"
    )
    assert trace["status"] == "changed" and duck.execute(sql) == [("BLUE",)]
    assert (duck.folder / "lookup.sqlite").stat().st_size
    with pytest.raises(ValueError):
        DuckDB(duck.path, {"events"}, {"colors"}, duck.folder)


def test_selected_v1_validates_the_revised_query_in_duckdb(duck, provider):
    first = "SELECT hue FROM colors WHERE 1=0"
    fixed = "SELECT hue FROM colors WHERE hue='blue'"
    client = provider({"sql": first}, {"sql": fixed})
    result = prepare(duck, PRESETS["selected-v1"], client, "m")("Which blue hue?")
    assert result["rows"] == [("BLUE",)]
    assert len(client.requests) == 2 and "evidence" not in client.body(0)
    assert client.body()["evidence"] == dict(
        previous_sql=first, execution_signal="empty"
    )
    assert result["raw_sql"] == fixed and result["sql"] == fixed.replace("blue", "BLUE")


def test_duckdb_scope(duck):
    import duckdb

    assert duck.execute("WITH a AS (SELECT hue FROM colors) SELECT * FROM a")
    assert duck.execute("SELECT * FROM range(1,3)") == [(1,), (2,)]
    with pytest.raises(QueryError):
        duck.execute("SELECT missing FROM colors")
    for sql in (
        "DROP TABLE colors",
        "SELECT 1; SELECT 2",
        "SELECT * FROM staging",
        "SELECT * FROM (SELECT * FROM staging) t",
        "SELECT * FROM duckdb_tables()",
        "SELECT * FROM main.range(3)",
        "SELECT * FROM information_schema.tables",
        "SELECT * FROM read_csv('/etc/hosts')",
    ):
        with pytest.raises((ValueError, duckdb.Error)):
            duck.execute(sql)


def test_g1_duckdb_authorization_and_diagnostic(duck, provider):
    from healthbench.agent import prepare
    from healthbench.config import PRESETS

    assert duck.compile("SELECT * FROM staging").status == "blocked"
    assert duck.compile("SELECT * FROM events").status == "ok"
    bad = "SELECT unknown_column FROM colors"
    client = provider({"sql": bad}, {"sql": "SELECT hue FROM colors"})
    result = prepare(duck, PRESETS["g1"], client, "m")("Color?")
    assert result["rows"] == [("BLUE",)] and len(client.requests) == 2
    assert "DuckDB" in client.requests[-1]["messages"][0]["content"]
    assert client.body()["previous_sql"] == bad and "hidden" not in str(client.requests)
    for preset in ("focus-v1", "confidence-v1"):
        with pytest.raises(ValueError, match="SQLite"):
            prepare(duck, PRESETS[preset], client, "m")
