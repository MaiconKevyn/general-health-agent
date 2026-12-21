from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import conditional, inference, semantic_ask, temporal
from research import h2

ORDERS = (
    "CREATE TABLE orders(created_at TIMESTAMP, delivered_at TIMESTAMP, amount REAL);"
)


@pytest.mark.parametrize(
    "question,expected",
    [
        ("How many orders in 2020?", "competing"),
        ("Quantos pedidos por mês?", "competing"),
        ("Pedidos de maiores de 18 anos", "no_time"),
        ("Clientes com 20 anos de idade em 2021", "competing"),
        ("Which orders cost the most?", "no_time"),
        ("When was the order delivered?", "competing"),
    ],
)
def test_conditional(question, expected):
    assert conditional.route(ORDERS, question, {}) == expected


def test_competition_scoped_to_one_relation():
    q = "Total invoices by year?"
    ddl = "CREATE TABLE invoices(posted DATE);"
    assert conditional.route(ddl + ORDERS, q, {}) == "no_competition"
    assert (
        conditional.route(ddl + "CREATE TABLE fees(x DATE);", q, {}) == "no_competition"
    )
    assert conditional.route("CREATE VIEW v AS SELECT 1", q, {}) == "no_schema"
    ddl = "CREATE TABLE ledger(x TEXT,y TEXT)"
    evidence = {
        "profile": {"tables": {"ledger": [20, True, {"x": [1, 0, 1, "9999_99_99"]}]}},
        "documentation": {"definitions": {"ledger.y": "Data de lançamento."}},
    }
    assert conditional.route(ddl, q, evidence) == "competing"
    assert conditional.route(ddl, q, {}) == "no_competition"


@pytest.mark.parametrize("active", [False, True])
@pytest.mark.parametrize("documented", [False, True])
def test_conditional_call_matches_selected_parent(tmp_path, active, documented):
    db = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(db)) as c:
        c.executescript(
            ORDERS + "INSERT INTO orders VALUES('2020-01-01','2021-01-01',42);"
        )
    doc = (
        {"tables": {"orders": {"columns": {"delivered_at": "Reporting date."}}}}
        if documented
        else None
    )
    question = "How many orders in 2020?" if active else "How many orders?"

    def run(variant):
        client = Mock()
        obj = dict.fromkeys(inference.DETAILS["f3"])
        if active:
            obj.update(
                time_basis="schema", time_columns=["created_at"], time_event="creation"
            )
        obj["sql"] = "SELECT COUNT(*) FROM orders" + (
            " WHERE created_at < '2021-01-01'" if active else ""
        )
        choice = Mock(finish_reason="stop")
        choice.message.content = json.dumps(obj)
        send = client.chat.completions.create
        send.return_value.choices = [choice]
        result = semantic_ask.ask(
            client, "mock", db, question, variant=variant, dictionary=doc
        )
        send.assert_called_once()
        assert result["rows"] == [(1,)]
        return result, send.call_args.kwargs

    result, payload = run("h2")
    assert result["route"] == ("competing" if active else "no_time")
    assert "route" not in json.loads(payload["messages"][1]["content"])
    if active or documented:
        assert payload == run("h1" if active else "f6")[1]
    else:
        assert payload["response_format"] == inference.format_for("f3")
        assert payload["messages"][0]["content"].endswith(inference.PROMPTS["f3"])
        assert temporal.INSTRUCTIONS not in payload["messages"][0]["content"]


def test_schedule():
    pairs = list(h2.schedule())
    assert pairs == list(h2.schedule())
    assert len(set(pairs)) == len(pairs) == 600


def test_replay_uses_the_prior_route_only():
    from research import h2_tables as tables

    prev = tables.history()
    current = tables.sem.rows(tables.STUDY / "paired.csv")
    combined = tables.combine(prev, current)
    for r in combined:
        assert r["replay"] == r["h1" if r["route"] == "competing" else "base"]
    current[0], current[1] = current[1], current[0]
    with pytest.raises(ValueError, match="Misaligned"):
        tables.combine(prev, current)


def test_published_h2():
    from research import h2_tables as tables

    metrics, contrasts, usage, replay = tables.verify()
    totals = {(r["dataset"], r["arm"]): r for r in metrics}
    assert len(totals) == 19 and len(usage) == len(replay) == 6
    assert sum(bool(c["p_holm"]) for c in contrasts) == 12
    for c in contrasts:
        control = totals[c["dataset"], c["control"]]
        h = totals[c["dataset"], "h2"]
        assert h["accepted"] - control["accepted"] == c["gains"] - c["losses"]
        assert (
            h["refused"] - control["refused"]
            == c["refusal_gains"] - c["refusal_losses"]
        )
        assert c["gains"] == c["on_gains"] + c["off_gains"]
        assert c["losses"] == c["on_losses"] + c["off_losses"]
    for r in replay:
        assert (
            r["replay_hits"] + r["fresh_gains"] - r["fresh_losses"]
            == totals[r["dataset"], "h2"]["accepted"]
        )
