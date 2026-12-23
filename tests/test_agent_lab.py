from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

import healthbench_lab as lab
from healthbench_lab import focus
from research.lab_reliability import fit, reliability


@pytest.fixture
def setup(tmp_path, monkeypatch):
    db = tmp_path / "test.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript("""
          CREATE TABLE parcels(id INTEGER PRIMARY KEY, region TEXT, mass REAL, origin TEXT);
          CREATE TABLE spare(k INTEGER, unused TEXT, description TEXT, padding INTEGER);
          INSERT INTO parcels VALUES(1,'Central',4.5,'private result');
        """)

    def describe(client, model, chunk):
        return {"descriptions": dict.fromkeys(chunk["fields"])}

    monkeypatch.setattr(lab.induction, "describe", describe)

    def run(
        variant, sqls, calibration=None, question="parcel mass in Central", audit=False
    ):
        client = Mock()
        create = client.chat.completions.create

        def reply(sql):
            msg = Mock(content=json.dumps({"sql": sql}))
            return Mock(choices=[Mock(message=msg, finish_reason="stop")], usage=None)

        create.side_effect = [reply(sql) for sql in sqls]
        ask = lab.prepare(
            client,
            "fake",
            db,
            tmp_path / "cache",
            variant=variant,
            calibration=calibration,
        )
        result = ask(question, audit=audit)
        assert all(call.kwargs["store"] is False for call in create.call_args_list)
        assert len(result["calls"]) == create.call_count
        return result, [
            json.loads(call.kwargs["messages"][1]["content"])
            for call in create.call_args_list
        ]

    return db, run


def test_focus_filters_and_grounds(setup):
    _, run = setup
    result, [payload] = run(
        "focus-v1", ["SELECT mass FROM parcels WHERE region='central'"]
    )
    assert result["focused"] and result["rows"] == [(4.5,)]
    assert "spare" not in payload["schema"] and "origin" not in payload["schema"]
    assert "region" in payload["schema"] and "id" in payload["schema"]
    assert result["schema_bytes"] < result["full_bytes"]
    result, [payload] = run("focus-v1", [None], question="xyz")
    assert not result["focused"] and "spare" in payload["schema"]


def test_composite_bridge_and_disconnected_fallback():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript("""
        CREATE TABLE people(a, b, surname, info, PRIMARY KEY(a,b));
        CREATE TABLE sites(id PRIMARY KEY, district, spare);
        CREATE TABLE visits(p,q,s REFERENCES sites(id),day,FOREIGN KEY(p,q) REFERENCES people);
        CREATE TABLE misc(salary);
        """)
        schema = focus.inspect(conn, lab.induction.columns(conn))
        spec = json.loads(focus.select(schema, "surname by district", None, {}))
        assert set(spec["selected_tables"]["visits"]["columns"]) == {"p", "q", "s"}
        assert ["visits", "people", [["p", "a"], ["q", "b"]]] in spec["foreign_keys"]
        assert "info" not in spec["selected_tables"]["people"]["columns"]
        assert not focus.select(schema, "surname and salary", None, {})
        conn.execute("CREATE VIEW vw AS SELECT a FROM people")
        assert focus.inspect(conn, lab.induction.columns(conn)) is None


@pytest.mark.parametrize(
    "sql,signal",
    [
        ("SELECT broken FROM parcels", "sql_error"),
        ("SELECT origin FROM parcels WHERE mass>100", "empty"),
        ("SELECT max(mass) FROM parcels WHERE mass>100", "all_null"),
        ("SELECT abs(-9223372036854775808)", "sql_error"),
    ],
)
def test_execution_signal_one_recheck_no_raw_data(setup, sql, signal):
    _, run = setup
    result, [first, second] = run("repair-v1", [sql, "SELECT mass FROM parcels"])
    assert result["initial_signal"] == signal and result["rows"] == [(4.5,)]
    assert second["evidence"] == dict(
        first["evidence"], previous_sql=sql, execution_signal=signal
    )
    assert "private result" not in json.dumps(second)
    result, _ = run("repair-v1", [sql, sql])
    assert result["signal"] == signal
    assert result["status"] == ("failed" if signal == "sql_error" else "executed")


@pytest.mark.parametrize(
    "sql,status",
    [
        (None, "abstained"),
        ("DELETE FROM parcels", "failed"),
        ("WITH c AS (SELECT 1) DELETE FROM parcels", "failed"),
        ("SELECT origin FROM parcels", "executed"),
        ("SELECT 0", "executed"),
    ],
)
def test_preserve_abstention_success_and_authorization(setup, sql, status):
    db, run = setup
    result, _ = run("repair-v1", [sql])
    assert result["status"] == status
    assert lab.database.execute(db, "SELECT count(*) FROM parcels") == [(1,)]


def test_local_agreement_requires_independent_calibration(setup):
    _, run = setup
    sql = "SELECT mass FROM parcels"
    calibration = fit(
        [("train", "ok", (2, 2), True)] * 60,
        evaluation_families=["eval"],
        threshold=0.9,
    )
    for policy, third, expected, key in [
        (calibration, sql, "executed", (2, 2)),
        (None, sql, "abstained", (2, 2)),
        (calibration, "SELECT 4.5", "abstained", (2, 1)),
        (calibration, None, "abstained", (1, 1)),
        (calibration, "SELECT 5", "abstained", (1, 1)),
    ]:
        result, prompts = run("confidence-v1", [sql, sql, third], policy)
        assert result["status"] == expected and result["agreement"] == key
        assert prompts[0] == prompts[1] == prompts[2]
        if expected == "abstained":
            assert not result["sql"] and not result["rows"]
    with pytest.raises(ValueError, match="overlapping"):
        fit([("eval", "ok", (2, 2), True)], evaluation_families=["eval"], threshold=0.9)
    assert not lab.Calibration((((2, 2), 1, 1),), 0.9).decide((2, 2))["accept"]
    assert reliability(
        ["hit"] * 722
        + ["refused"] * 202
        + ["wrong"] * 200
        + ["attempt"] * 30
        + ["miss"] * 9
    )["rs10"] == pytest.approx(-118.31, abs=0.005)


def test_calibration_capture_is_opt_in_and_excludes_rows(setup):
    _, run = setup
    sql = "SELECT origin FROM parcels"
    default, _ = run("confidence-v1", [sql] * 3)
    assert "initial_sql" not in default
    record, prompts = run("confidence-v1", [sql] * 3, audit=True)
    assert record["initial_sql"] == sql and record["agreement"] == (2, 2)
    assert record["rows"] == [] and record["sql"] is None
    assert "private result" not in json.dumps(prompts)


@pytest.mark.parametrize("sql", ["SELECT NULL", "SELECT 1 WHERE 0"])
def test_no_extra_draws_on_unusable_support(setup, sql):
    _, run = setup
    result, _ = run("confidence-v1", [sql], lab.Calibration((((0, 0), 100, 100),), 0.5))
    assert result["status"] == "abstained" and result["checks"] == []


def test_reject_foreign_read_and_failed_diagnostic(setup):
    _, run = setup
    result, _ = run("repair-v1", ["SELECT sql FROM sqlite_schema"])
    assert result["signal"] == "blocked"
    result, _ = run("repair-v1", ["SELECT absent FROM parcels", None])
    assert result["status"] == "abstained" and result["rows"] == []
