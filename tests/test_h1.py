from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import inference, semantic_ask, temporal
from research import h1


def client_for(sql, basis="explicit", fields=("opened",), event="opening"):
    client = Mock()
    choice = Mock(finish_reason="stop")
    choice.message.content = json.dumps(
        dict(
            dict.fromkeys(inference.DETAILS["f3"]),
            time_basis=basis,
            time_event=event,
            time_columns=fields,
            sql=sql,
        )
    )
    client.chat.completions.create.return_value.choices = [choice]
    return client


@pytest.mark.parametrize(
    "table,field,basis",
    [
        ("tickets", "opened", "explicit"),
        ("invoices", "posted", "documentation"),
        ("trips", "departed", "schema"),
    ],
)
def test_time_roles(tmp_path, table, field, basis):
    path = tmp_path / "events.sqlite"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(f"""CREATE TABLE {table}({field} DATE, closed DATE);
            INSERT INTO {table} VALUES('2022-03-10','2023-04-10');""")
    client = client_for(
        f"SELECT COUNT(*) FROM {table} t WHERE t.{field} < '2023-01-01'",
        basis,
        [field],
        field,
    )
    doc = (
        {"tables": {table: {"columns": {field: "Reporting period date."}}}}
        if basis == "documentation"
        else None
    )
    result = semantic_ask.ask(
        client, "mock", path, "How many in 2022?", variant="h1", dictionary=doc
    )
    assert result["rows"] == [(1,)] and result["time_check"] == "matched"
    client.chat.completions.create.assert_called_once()
    sent = client.chat.completions.create.call_args.kwargs
    assert not sent["store"]
    data = json.loads(sent["messages"][1]["content"])
    assert set(data) == {"schema", "evidence", "question"}
    assert ("documentation" in data["evidence"]) == (doc is not None)
    assert (
        "time_basis"
        not in inference.format_for("f3")["json_schema"]["schema"]["properties"]
    )


@pytest.mark.parametrize(
    "basis,sql,status",
    [
        (
            "explicit",
            "SELECT 'opened' AS opened FROM t WHERE closed IS NULL",
            "missing",
        ),
        ("ambiguous", "SELECT opened FROM t", "ambiguous"),
        ("documentation", "SELECT opened FROM t", "unsupported"),
        ("none", "SELECT opened FROM t", "inconsistent"),
        ("schema", None, "abstained"),
    ],
)
def test_abstain_without_repair(basis, sql, status):
    client = client_for(sql, basis)
    result = temporal.predict(
        client, "mock", "t(opened, closed)", "?", {}, dialect="DuckDB"
    )
    assert (
        result["sql"] is None
        and result["proposed_sql"] == sql
        and result["time_check"] == status
    )
    client.chat.completions.create.assert_called_once()


def test_interval_and_no_time():
    for sql, basis, fields, event in [
        ("SELECT count(*) FROM t", "none", [], None),
        (
            'SELECT "CLOSED" - opened FROM t',
            "explicit",
            ["opened", "closed"],
            "duration",
        ),
    ]:
        result = temporal.predict(
            client_for(sql, basis, fields, event),
            "mock",
            "t(opened, closed)",
            "?",
            {},
            dialect="DuckDB",
        )
        assert result["sql"] == sql
    assert temporal.predict(client_for("SELECT 1", fields="x"), "mock", "", "?", {})[
        "invalid"
    ]


def test_paired_sample():
    jobs = list(h1.schedule())
    assert jobs == list(h1.schedule())
    assert len(jobs) == len(set(jobs)) == 1100
    assert set(jobs) == {
        (name, i, arm)
        for name in h1.DATASETS
        for i in range(100)
        for arm in h1.controls(name)
        if arm != "f6"
    }
    assert h1.controls("sihrd9") == ("f6", "h1")
    assert h1.controls("spider") == ("f3", "h1")


def test_switches_and_denominators():
    from research import h1_tables as tables

    group = [
        {"base": "missed", "h1": "correct_sql"},
        {"base": "correct_sql", "h1": "wrong_result"},
        {"base": "wrong_result", "h1": "correct_sql"},
        {"base": "missed", "h1": "missed"},
    ]
    assert tables.switches(group, tables.HITS) == (2, 1)
    with pytest.raises(ValueError, match="Incomplete"):
        tables.summarize(group)


def test_published_h1():
    from research import h1_tables as tables

    rows, usage = tables.verify()
    assert len(rows) == 6 and len(usage) == 12
    assert sum(r["n"] for r in rows) == 514
    assert sum(r["unanswerable"] for r in rows) == 86
    for r in rows:
        assert r["gains"] - r["losses"] == r["h1_hits"] - r["base_hits"]
        assert (
            r["refusal_gains"] - r["refusal_losses"]
            == r["h1_refused"] - r["base_refused"]
        )
        for arm in ("base", "h1"):
            assert (
                sum(r[arm + "_" + k] for k in ("missed", "executed", "failures"))
                == r["n"]
            )
            assert (
                sum(r[arm + "_" + k] for k in ("refused", "attempts", "invalid_u"))
                == r["unanswerable"]
            )
