from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import h10, h14, h16, h17


def response(**obj):
    res = Mock()
    res.choices = [Mock(finish_reason="stop")]
    res.choices[0].message.content = json.dumps(obj)
    return res


def test_direct_sql_then_h14(tmp_path, monkeypatch):
    path = tmp_path / "demo.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE orders(opened DATE, closed DATE);INSERT INTO orders VALUES('2024-01-01','2025-02-01');"
        )
    monkeypatch.setattr(
        h17.induction,
        "describe",
        lambda *_: {"descriptions": {"c0": "Opening date", "c1": "Closing date"}},
    )
    client = Mock()
    create = client.chat.completions.create
    create.side_effect = [
        response(sql="SELECT COUNT(*) FROM orders WHERE opened >= '2025-01-01'"),
        response(choice=1, source="documented", quote="Accounting date"),
    ]
    result = h17.prepare(
        client,
        "model",
        path,
        tmp_path / "cache",
        external={"tables": {"orders": {"columns": {"closed": "Accounting date"}}}},
    )("How many orders in 2025?")
    assert (
        result["decision"] == "repaired"
        and result["rows"] == [(1,)]
        and "plan" not in result
    )
    first, second = [x.kwargs for x in create.call_args_list]
    assert not first["store"] and not second["store"]
    assert list(first["response_format"]["json_schema"]["schema"]["properties"]) == [
        "sql",
    ]
    assert second["response_format"] == h14.h13.contract()
    assert "plan" not in json.loads(second["messages"][1]["content"])


def test_invalid_pair_and_abstention():
    context = dict(
        dialect="DuckDB",
        question="How many?",
        reference_time=None,
        entries={},
        evidence={},
        ddl="schema",
    )
    profile = dict(fields={}, primary={}, keys=[], edges=[])
    with pytest.raises(ValueError):
        h17.prepare_job(dict(context, gold="private"), profile)
    job = h17.prepare_job(context, profile)
    c = Mock()
    c.chat.completions.create.side_effect = [
        response(plan=None, sql="SELECT 1"),
        response(sql=None),
    ]
    assert h17.predict(c, "model", **job)["invalid"]
    first = h17.predict(c, "model", **job)
    assert first["sql"] is None and "invalid" not in first
    assert (
        "DuckDB" in c.chat.completions.create.call_args.kwargs["messages"][0]["content"]
    )
    review = h17.review_job(job, first, {}, dict(grain={}, edges=[]))
    assert h14.predict(None, "model", **review)["decision"] == "skipped"


def test_checkpoint_pairs_review_to_its_own_draft(tmp_path):
    from research import h17 as run

    (tmp_path / "sample").mkdir()
    (tmp_path / "profiles").mkdir()
    profile = dict(fields={}, primary={}, keys=[], edges=[])
    run.freeze(
        tmp_path / "profiles" / "key.json",
        dict(facts={}, graph=dict(grain={}, edges=[]), cardinality=profile),
    )
    context = dict(
        dialect="SQLite",
        question="How many?",
        reference_time=None,
        entries={},
        evidence={},
        ddl="schema",
    )
    raw = json.dumps(dict(h17.prepare_job(context, profile), catalog_id="key"))
    draft = run.stamp(
        dict(
            sql=None,
            tier="default",
            model=run.sihrd9.MODEL,
            response_id="mock",
        ),
        0,
        "h17draft",
        raw,
    )
    run.freeze(run.h10.path(tmp_path, "sample", 0, "h17draft"), draft)
    first, job, serialized = run.review_input(tmp_path, "sample", 0, raw)
    rec = run.stamp(h14.predict(None, "model", **job), 0, "h17", serialized, first)
    assert run.verify(tmp_path, "sample", 0, raw, rec) == draft
    with pytest.raises(ValueError, match="Unpaired generation"):
        run.verify(tmp_path, "sample", 0, raw, dict(rec, draft_hash="wrong"))
    with pytest.raises(ValueError, match="Local record drift"):
        run.verify(tmp_path, "sample", 0, raw, dict(rec, sql="SELECT 1"))


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
@pytest.mark.parametrize(
    "entries",
    [{}, {"orders.customer": {"declared": "TEXT", "documented": "Client key"}}],
)
def test_controls_differ_only_as_planned(dialect, entries):
    client = Mock()
    create = client.chat.completions.create
    create.side_effect = [
        response(sql=None),
        response(plan=None, sql=None),
        response(sql=None),
    ]
    data = dict(
        ddl="create table orders(customer text)",
        question="How many clients?",
        evidence={"candidate_database_values": []},
        entries=entries,
        reference_time=None,
    )
    profile = dict(
        primary_keys={},
        field_patterns={"orders.customer": {"pattern": "repeated", "scope": "prefix"}},
        links=[],
    )
    h10.predict(client, "model", **data)
    h16.predict(client, "model", **data, dialect=dialect, cardinality=profile)
    result = h17.predict(client, "model", **data, dialect=dialect, cardinality=profile)
    baseline, planned, direct = [c.kwargs for c in create.call_args_list]
    assert "plan" not in result and "invalid" not in result
    assert direct["messages"][1] == planned["messages"][1]
    assert direct["messages"][0]["content"] == baseline["messages"][0][
        "content"
    ].replace("SQLite", dialect)
    assert direct["response_format"] == baseline["response_format"]
    payload = json.loads(direct["messages"][1]["content"])
    assert payload["evidence"].pop("cardinality") == profile
    assert payload == json.loads(baseline["messages"][1]["content"])
    assert not direct["store"]


def test_h17_tables():
    from research import h17_tables as t

    (
        metrics,
        comparisons,
        usage,
        decisions,
        issues,
        routes,
        drafts,
        overall,
    ) = t.verify()
    ref = next(x["accepted"] for x in overall if x["arm"] == "h17")
    assert all(x["accepted"] + x["h17_gains"] - x["h17_losses"] == ref for x in overall)
    mine = [r for r in metrics if r["arm"] == "h17"]
    assert sum(x["n"] for x in mine) == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 12 and {(x["dataset"], x["control"]) for x in primary} == {
        (n, c) for n in t.old.EXPECTED for c in ("h14", "h16")
    }
    assert sum(x["calls"] for x in usage if x["arm"] == "h17draft") == 600
    assert sum(x["calls"] for x in usage if x["arm"] == "h17review") == sum(
        x["reviewed"] for x in drafts
    )
    assert sum(x["accepted"] for x in mine) == sum(
        x["initial_accepted"] + x["gains"] - x["losses"] for x in drafts
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for key in ("gains", "losses"):
            for control in ("h14", "h16"):
                assert sum(x[key + "_vs_" + control] for x in table) == sum(
                    x[key] for x in primary if x["control"] == control
                )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["review_input"] = "1"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)
    pairs = t.rows(t.STUDY / "paired.csv")
    pairs[0]["links"] = "9"
    with pytest.raises(ValueError, match="Invalid cardinality profile"):
        t.combine(pairs)
