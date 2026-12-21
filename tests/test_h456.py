from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import d1, d1_variants as variants
from research import h456


def mock_response(**obj):
    client = Mock()
    c = Mock(finish_reason="stop")
    c.message.content = json.dumps(obj)
    client.chat.completions.create.return_value.choices = [c]
    return client


@pytest.mark.parametrize("table", ["tickets", "invoices"])
def test_contract_and_d1_context(tmp_path, table):
    path = tmp_path / "test.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(f"""CREATE TABLE {table}(region TEXT,opened DATE,closed DATE);
        INSERT INTO {table} VALUES ('Alberta','2020-01-01','2022-01-01');""")
    sql = f"SELECT count(*) FROM {table} WHERE region='alberta'"
    q = f"How many {table} in Alberta?"
    payloads = {}
    for arm in ("d1", *variants.ARMS):
        client = mock_response(
            sql=sql, **({"answer_columns": ["count"]} if arm == "h6" else {})
        )
        if arm == "d1":
            result = d1.ask(client, "mock", path, q)
        else:
            result = variants.ask(client, "mock", path, q, variant=arm)
        assert result["rows"] == [(1,)]
        call = client.chat.completions.create
        call.assert_called_once()
        payloads[arm] = call.call_args.kwargs
    assert payloads["d1"] == payloads["h5"]

    def evidence(a):
        return json.loads(payloads[a]["messages"][1]["content"])["evidence"]

    assert evidence("h6") == evidence("d1")
    assert set(evidence("h4")) == {"candidate_database_values", "profile"}
    assert (
        evidence("h4")["candidate_database_values"]
        == evidence("d1")["candidate_database_values"]
    )
    assert payloads["h4"]["messages"][0] == payloads["d1"]["messages"][0]


@pytest.mark.parametrize(
    "basis,check",
    [
        ("explicit", "matched"),
        ("documentation", "unsupported"),
        ("ambiguous", "ambiguous"),
    ],
)
def test_temporal_routing(basis, check):
    client = mock_response(
        sql="SELECT min(t) FROM events",
        time_event="start",
        time_columns=["t"],
        time_basis=basis,
    )
    result = variants.predict(
        client,
        "mock",
        "CREATE TABLE events(t DATE, u DATE);",
        "When was the first event?",
        None,
        arm="h5",
        dialect="DuckDB",
    )
    assert result["route"] == "competing" and result["check"] == check
    assert bool(result["sql"]) == (check == "matched")
    assert (
        "DuckDB"
        in client.chat.completions.create.call_args.kwargs["messages"][0]["content"]
    )


@pytest.mark.parametrize(
    "sql,check",
    [
        ("WITH g AS (SELECT x,y FROM t) SELECT x FROM g", "matched"),
        ("SELECT k,COUNT(*) FROM t GROUP BY k", "mismatch"),
        ("SELECT COUNT(*) FROM t", "matched"),
        ("SELECT * FROM t", "unchecked"),
        ("SELECT t.* FROM t", "unchecked"),
        ("SELECT a FROM t UNION SELECT b FROM u", "matched"),
        (None, "abstained"),
    ],
)
def test_output(sql, check):
    result = variants.predict(
        mock_response(sql=sql, answer_columns=["key"]),
        "mock",
        "",
        "Keys?",
        None,
        arm="h6",
    )
    assert result["check"] == check
    assert result["sql"] == (None if check == "mismatch" else sql)


def test_no_benchmark_context():
    assert len(set(h456.schedule())) == 1800
    raw = dict(
        ddl="CREATE TABLE t(x INTEGER)",
        question="Count?",
        evidence=None,
        reference_time=None,
        dialect="SQLite",
        profile={"tables": {}},
        gold="forbidden",
        id=7,
        documentation="text",
    )
    for arm in variants.ARMS:
        params = h456.build(raw, arm)
        assert set(params) == {
            "arm",
            "ddl",
            "dialect",
            "question",
            "reference_time",
            "evidence",
        }
        assert bool(params["evidence"]) == (arm == "h4")
    assert variants.predict(
        mock_response(sql="SELECT 1", answer_columns="one"),
        "mock",
        "",
        "?",
        None,
        arm="h6",
    )["invalid"]


def test_aggregate_contrasts():
    from research import h456_tables as t

    metrics, comparisons, ledger, routes = t.verify()
    lookup = {(r["dataset"], r["arm"]): r for r in metrics}
    assert len(ledger) == 18
    assert all(row["calls"] == 100 for row in ledger)
    assert sum(r["total"] for r in routes) == 1800
    primary = [r for r in comparisons if r["p_holm"]]
    assert len(primary) == 18
    assert all(r["control"] == "d1" for r in primary)
    for row in comparisons:
        key = row["dataset"]
        a = lookup[key, row["arm"]]
        b = lookup[key, row["control"]]
        assert a["accepted"] - b["accepted"] == row["gains"] - row["losses"]
        assert (
            a["refused"] - b["refused"] == row["refusal_gains"] - row["refusal_losses"]
        )
        assert a["executed"] + a["failures"] + a["missed"] == a["n"]
        assert a["refused"] + a["attempts"] + a["invalid_u"] == a["unanswerable"]
    for arm in variants.ARMS:
        assert sum(r["n"] for r in metrics if r["arm"] == arm) == 514


def test_reject_misaligned_rows():
    from research import h456_tables as t

    controls = t.rows(t.STUDY / "controls.csv")
    results = t.rows(t.STUDY / "paired.csv")
    results[0], results[1] = results[1], results[0]
    with pytest.raises(ValueError, match="Misaligned"):
        t.combine(controls, results)


def test_projection_audit():
    from research.h456_projection import width

    assert width("SELECT t.* FROM t") is None
    assert (
        width("WITH x AS (SELECT a,b,c FROM t) SELECT a, SUM(b) FROM x GROUP BY a") == 2
    )
    assert width("SELECT count(*) FROM x") == 1
    assert width(None) is None
