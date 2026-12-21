from contextlib import closing
import sqlite3
import json
from unittest.mock import Mock

import pytest
from healthbench import h13


def job(dialect="SQLite", **updates):
    return dict(
        dict(
            question="How many orders in 2025?",
            dialect=dialect,
            ddl="CREATE TABLE orders(opened DATE, closed DATE)",
            draft="SELECT count(*) FROM orders o WHERE o.opened >= '2025-01-01' AND o.opened < '2026-01-01'",
            evidence={},
            reference_time=None,
            entries={},
        ),
        **updates,
    )


def facts():
    return {
        "orders.opened": dict(declared="DATE", inferred="Start date"),
        "orders.closed": dict(
            declared="DATE", documented="Accounting date", inferred="Possible closure"
        ),
        "other.closed": dict(declared="DATE", documented="Other date"),
    }


def decide(j, **changes):
    return h13.decide(
        dict(dict(choice=1, source="documented", quote="Accounting date"), **changes),
        j,
        j["trigger"],
    )


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
def test_recovers_definition_outside_original_entries(dialect):
    original = job(dialect)
    j = h13.prepare_job(original, facts())
    assert original["entries"] == {} and j["trigger"] == "calendar"
    assert len(j["choices"]) == 1 and len(j["choices"][0]["spans"]) == 2
    assert "inferred" not in j["entries"]["orders.closed"]
    assert decide(j)["sql"] == original["draft"].replace("o.opened", 'o."closed"')
    for proposal in (
        dict(choice=8),
        dict(choice=True),
        dict(source="inferred"),
        dict(quote="fake"),
        dict(source="question", quote="orders"),
    ):
        assert decide(j, **proposal)["sql"] == original["draft"]
    j["choices"][0]["spans"] = [[0, 2]]
    assert decide(j)["decision"] == "unbound"


def test_role_requires_distinguishing_question_term():
    d = job(
        question="List clients by shipping region",
        draft="SELECT name FROM clients WHERE billing = 'West'",
    )
    meta = {
        "clients.billing": dict(declared="TEXT", inferred="Billing region"),
        "clients.shipping": dict(declared="TEXT", inferred="Shipping region"),
    }
    j = h13.prepare_job(d, meta)
    assert j["trigger"] == "role"
    assert decide(j, source="question", quote="region")["decision"] == "uncited"
    assert (
        decide(j, source="question", quote="shipping region")["decision"] == "repaired"
    )
    assert decide(j, quote="Shipping region")["decision"] == "uncited"


@pytest.mark.parametrize(
    "draft",
    [
        None,
        "SELECT (",
        "SELECT opened FROM orders",
        "SELECT * FROM orders o JOIN other b ON b.closed=o.opened WHERE opened > 0",
        "SELECT * FROM orders WHERE opened=closed",
    ],
)
def test_no_call_without_bound_conflict(draft):
    client = Mock()
    j = h13.prepare_job(job(draft=draft), facts())
    assert h13.predict(client, "model", **j)["decision"] == "skipped"
    client.chat.completions.create.assert_not_called()


def test_end_to_end_preserves_projection(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE orders(opened DATE,closed DATE); INSERT INTO orders VALUES('2024-01-02','2025-01-01');"
        )
    monkeypatch.setattr(
        h13.induction,
        "describe",
        lambda *_: {"descriptions": {"c0": "Opening date", "c1": "Closing date"}},
    )

    def response(obj):
        res = Mock()
        res.choices = [Mock(finish_reason="stop")]
        res.choices[0].message.content = json.dumps(obj)
        return res

    client = Mock()
    create = client.chat.completions.create
    create.side_effect = [
        response({"sql": job()["draft"]}),
        response(dict(choice=1, source="documented", quote="Accounting date")),
    ]
    result = h13.prepare(
        client,
        "model",
        path,
        tmp_path / "cache",
        external={"tables": {"orders": {"columns": {"closed": "Accounting date"}}}},
    )(job()["question"])
    assert result["rows"] == [(1,)] and result["decision"] == "repaired"
    assert create.call_count == 2 and not create.call_args.kwargs["store"]
    payload = json.loads(create.call_args.kwargs["messages"][1]["content"])
    assert set(payload) == {
        "draft",
        "schema",
        "question",
        "entries",
        "evidence",
        "dialect",
        "reference_time",
        "alternatives",
    }
    assert (
        "sql"
        not in create.call_args.kwargs["response_format"]["json_schema"]["schema"][
            "properties"
        ]
    )


def test_skip_integrity():
    from hashlib import sha256
    from research import h13 as run

    j = h13.prepare_job(job(draft=None), facts())
    raw = json.dumps(j)
    rec = dict(
        h13.predict(None, "model", **j),
        arm="h13",
        ordinal=0,
        job=sha256(raw.encode()).hexdigest(),
    )
    run.verify(rec, 0, raw)
    with pytest.raises(ValueError, match="Local record drift"):
        run.verify(dict(rec, response_id="not a call"), 0, raw)


def test_h13_tables():
    from research import h13_tables as t

    metrics, comparisons, usage, decisions, issues, routes = t.verify()
    assert sum(x["n"] for x in metrics if x["arm"] == "h13") == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h12" for x in primary)
    assert (
        sum(x["calls"] for x in usage)
        == sum(x["total"] for x in routes if x["route"] in h13.ACTIVE)
        == 109
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for arm in ("h10", "h12"):
            for key in ("gains", "losses"):
                assert sum(x[key + "_vs_" + arm] for x in table) == sum(
                    x[key] for x in comparisons if x["control"] == arm
                )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["input"] = "42"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)
