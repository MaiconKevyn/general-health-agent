"""Synthetic SQLite, optional DuckDB and paired controls for G.1."""

from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace

import pytest

from healthbench import agent, g1
from research import g1 as runner
from research import g1_repair, g1_score, g1_tables


def make_db(path, ddl):
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.executescript(ddl)
    return path


class Local:
    def __init__(self, *sql):
        self.sql = iter(sql)
        self.chat = SimpleNamespace(completions=self)
        self.prompts = []

    def create(self, **kwargs):
        self.prompts.append(kwargs["messages"])
        assert not kwargs["store"]
        assert kwargs["response_format"] == agent.FORMAT
        response = SimpleNamespace(
            message=SimpleNamespace(content=json.dumps({"sql": next(self.sql)})),
            finish_reason="stop",
        )
        return SimpleNamespace(
            choices=[response], model="mock", service_tier="local", usage=None, id=None
        )


@pytest.mark.parametrize("name,col", [("shops", "city"), ("clinics", "region")])
def test_revision_with_schema_only(tmp_path, name, col):
    db = make_db(
        tmp_path / "db",
        f"""
    CREATE TABLE events(owner INT);
    CREATE TABLE {name}(id INT,{col} TEXT);
    INSERT INTO events VALUES (1);
    INSERT INTO {name} VALUES (1,'Moon');
    """,
    )
    first = f"SELECT {col} FROM events"
    fixed = f"SELECT s.{col} FROM events e JOIN {name} s ON s.id=e.owner"
    client = Local(first, fixed)
    result = g1.ask(client, "mock", db, "Where?")
    assert result["rows"] == [("Moon",)]
    assert result["revised"] and result["initial_sql"] == first
    assert len(client.prompts) == 2
    data = json.loads(client.prompts[1][1]["content"])
    assert data["schema_matches"] == [f"{name}.{col}"]
    assert data["previous_sql"] == first
    assert set(data) - set(json.loads(client.prompts[0][1]["content"])) == {
        "compiler_error",
        "previous_sql",
        "schema_matches",
    }


@pytest.mark.parametrize(
    "sql,expected",
    [
        ("SELECT 1", "ok"),
        ("WITH x AS (SELECT 1) SELECT * FROM x", "ok"),
        ("SELECT * FROM sqlite_schema", "blocked"),
        ("PRAGMA user_version", "blocked"),
        ("SELECT * FROM t; DELETE FROM t", "blocked"),
        ("DELETE FROM t", "blocked"),
        ("SELECT load_extension('no')", "blocked"),
        (None, "no_sql"),
    ],
)
def test_no_unnecessary_attempts(tmp_path, sql, expected):
    db = make_db(tmp_path / "db", "CREATE TABLE t(id INT);")
    client = Local(sql)
    result = g1.ask(client, "mock", db, "Question")
    assert not result["revised"] and len(client.prompts) == 1
    assert result["initial_check"]["status"] == expected
    assert bool(result["sql"]) == (expected == "ok")


@pytest.mark.parametrize("retry", ["SELECT missing FROM t", "DELETE FROM t", None])
def test_reject_bad_repair(tmp_path, retry):
    db = make_db(tmp_path / "db", "CREATE TABLE t(id INT);")
    client = Local("SELECT oops FROM t", retry)
    result = g1.ask(client, "mock", db, "Question")
    assert result["revised"] and result["sql"] is None
    assert result["status"] == "abstained" and len(client.prompts) == 2


def test_checked_revision_gets_grounding(tmp_path):
    db = make_db(
        tmp_path / "db", "CREATE TABLE t(city TEXT); INSERT INTO t VALUES ('BLUE');"
    )
    result = g1.ask(
        Local("SELECT x FROM t", "SELECT city FROM t WHERE city='blue'"),
        "mock",
        db,
        "Question",
    )
    assert result["grounding"]["status"] == "changed"
    assert result["rows"] == [("BLUE",)]


def test_duckdb_preflight():
    duckdb = pytest.importorskip("duckdb")
    with duckdb.connect() as db:
        db.execute("create table orders(id int)")
        db.execute("create table other(id int)")

        def check(sql):
            return g1_repair.check(db, sql, {"orders"})

        assert check("SELECT id FROM orders").status == "ok"
        assert check("SELECT missing FROM orders").status == "error"
        assert check("SELECT id FROM other").status == "blocked"
        assert check("SELECT 1; SELECT 2").status == "blocked"
        assert check("DELETE FROM orders").status == "blocked"
        assert check("SELECT * FROM read_csv('x')").status == "blocked"
        assert check("EXPLAIN ANALYZE SELECT id FROM orders").status == "blocked"
        assert check("SELECT 1 FROM range(10)").status == "ok"


def test_checkpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(runner.pilot, "check_model", lambda: None)
    client = SimpleNamespace(
        complete=lambda m, s: dict(
            model=runner.pilot.MODEL, finish_reason="stop", text='{"sql":"SELECT 1"}'
        )
    )
    path = tmp_path / "r.json"
    runner.request(client, [], path)
    assert runner.request(None, [], path)["sql"] == "SELECT 1"
    with pytest.raises(ValueError, match="Mismatched"):
        runner.request(None, ["changed"], path)


def test_score_reuses_same_sql(tmp_path, monkeypatch):
    calls = []

    def evaluate(db, judge, case, target, sql, invalid, series):
        assert series
        calls.append(sql)
        return dict(status="exato" if sql == "SELECT 1" else "BinderException", cm=0.5)

    monkeypatch.setattr(g1_score.scoring, "evaluate", evaluate)
    rows = []
    first = dict(
        invalid=False, elapsed_s=1, usage=dict(prompt_eval_count=20, eval_count=6)
    )
    for i in range(400):
        changed = i % 4 == 0
        case = dict(difficulty=g1_tables.LEVELS[i % 4])
        decision = dict(
            position=i,
            initial_check=dict(status="error" if changed else "ok"),
            final_check=dict(status="ok"),
            revised=changed,
            elapsed_s=1,
            sql="SELECT 1",
            initial_sql="SELECT bad" if changed else "SELECT 1",
            invalid=False,
        )
        rows.append(
            g1_score.assess(
                None, None, case, None, decision, first, first if changed else None
            )
        )
    assert len(calls) == 500
    g1_tables.publish(tmp_path, rows)
    assert g1_tables.verify(tmp_path)[1]["gains"] == 100
    assert g1_tables.diagnostics(rows)[0]["attempts"] == 100
    rows[1]["g1"] = "mismatch"
    with pytest.raises(ValueError, match="Valid input changed"):
        g1_tables.validate(rows)


def test_full_pipeline_rechecks_and_resumes(tmp_path, monkeypatch):
    duckdb = pytest.importorskip("duckdb")
    db = tmp_path / "sample.duckdb"
    with duckdb.connect(str(db)) as conn:
        conn.execute("CREATE TABLE orders(id INT)")
    make_db(tmp_path / "catalog.sqlite", "CREATE TABLE orders(id INT);")
    cases = [
        dict(question=str(i), difficulty=k) for i, k in enumerate(g1_tables.LEVELS)
    ]
    runner.freeze(
        tmp_path / "jobs.json",
        dict(
            ddl="CREATE TABLE orders(id INT);",
            jobs=[dict(question=c["question"], evidence={}) for c in cases],
        ),
    )
    responses = iter(
        [
            "SELECT id FROM orders",
            "SELECT nope FROM orders",
            "SELECT nope FROM orders",
            "DELETE FROM orders",
            "SELECT id FROM orders",
            "SELECT still_missing FROM orders",
        ]
    )
    calls = []

    def complete(messages, schema):
        calls.append(messages)
        return dict(
            model=runner.pilot.MODEL,
            finish_reason="stop",
            elapsed_s=1,
            text=json.dumps({"sql": next(responses)}),
        )

    monkeypatch.setattr(
        runner, "local_client", lambda: SimpleNamespace(complete=complete)
    )
    monkeypatch.setattr(runner.pilot, "check_model", lambda: None)
    old = g1_repair.check
    monkeypatch.setattr(g1_repair, "check", lambda con, sql: old(con, sql, {"orders"}))
    for _ in range(2):
        runner.initial(tmp_path, cases, {})
        runner.verify_first(tmp_path, cases, {})
        g1_repair.repair(tmp_path, db, cases)
    assert len(calls) == 6
    decisions = [runner.read(tmp_path / "decisions" / f"{i}.json") for i in range(4)]
    assert [d["final_check"]["status"] for d in decisions] == [
        "ok",
        "ok",
        "error",
        "blocked",
    ]
    assert [d["revised"] for d in decisions] == [False, True, True, False]
    assert [d["sql"] for d in decisions] == ["SELECT id FROM orders"] * 2 + [None, None]
    (tmp_path / "initial/0.json").write_text("{}")
    with pytest.raises(ValueError, match="changed first"):
        runner.verify_first(tmp_path, cases, {})


def test_reference_guided_audit_changes_column_spans_only():
    from research.g1_date_audit import substitute

    sql = """SELECT i.dt_inter, "DT_INTER", 'DT_INTER' FROM t i"""
    ref = "SELECT DT_SAIDA FROM t"
    assert (
        substitute(sql, ref) == """SELECT i.DT_SAIDA, "DT_SAIDA", 'DT_INTER' FROM t i"""
    )
    assert substitute(sql, sql) is None
    assert substitute("SELECT DT_INTER,DT_SAIDA FROM t", ref) is None


def test_published_pairs():
    d1, g1_row = g1_tables.verify()[:2]
    assert (d1["accepted"], g1_row["accepted"]) == (151, 157)
    assert (g1_row["gains"], g1_row["losses"]) == (6, 0)
    assert g1_row["executed"] - d1["executed"] == 40
    assert g1_row["abstained"] == 45 and g1_row["failed"] == 3
    assert float(g1_row["p_exact"]) == 0.03125
