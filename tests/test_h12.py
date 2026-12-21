import json
from contextlib import closing
import sqlite3
from unittest.mock import Mock
import pytest

from healthbench import h12


def job(**updates):
    return dict(
        dict(
            draft="SELECT count(*) AS n FROM orders WHERE opened >= '2025-01-01'",
            dialect="SQLite",
            question="How many orders in 2025?",
            entries={"orders.closed": {"documented": "accounting date"}},
            ddl="CREATE TABLE orders(opened DATE,closed DATE)",
            reference_time=None,
            evidence={},
        ),
        **updates,
    )


def review(sql, **updates):
    return dict(
        dict(
            issue="time",
            source="documented",
            quote="accounting date",
            field="orders.closed",
            action="repair",
            sql=sql,
        ),
        **updates,
    )


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
def test_selective_review(dialect):
    j = job(dialect=dialect)
    assert h12.route(**j) == "time"
    corrected = j["draft"].replace("opened", "closed")
    assert h12.decide(review(corrected), j, "time")["decision"] == "repaired"
    assert (
        h12.decide(review(corrected, quote="not cited"), j, "time")["decision"]
        == "uncited"
    )
    for changed in ["count(*), closed", "max(closed)", "DISTINCT count(*)", "sum(1)"]:
        assert (
            h12.decide(review(corrected.replace("count(*)", changed)), j, "time")[
                "decision"
            ]
            == "protected"
        )
    for clause in [" GROUP BY closed", " ORDER BY closed", " LIMIT 5"]:
        assert (
            h12.decide(review(corrected + clause), j, "time")["decision"] == "protected"
        )
    assert (
        h12.decide(
            review(None, action="abstain", source="question", field="", quote="orders"),
            j,
            "time",
        )["decision"]
        == "restricted"
    )


def test_nested_projection_and_filter():
    original = "WITH x AS (SELECT closed, opened FROM orders WHERE opened IS NOT NULL) SELECT * FROM x"
    j = job(draft=original, question="Which orders?")
    assert h12.route(**j) == "filter"
    corrected = original.replace("WHERE opened", "WHERE closed")
    assert h12.decide(review(corrected), j, "filter")["decision"] == "repaired"
    assert (
        h12.decide(
            review(corrected.replace("closed, opened", "opened, closed")), j, "filter"
        )["decision"]
        == "protected"
    )


@pytest.mark.parametrize(
    "sql,route",
    [
        (None, "abstention"),
        ("SELECT (", "unparsed"),
        ("SELECT id FROM users", "simple"),
    ],
)
def test_skipped_does_not_call_model(sql, route):
    client = Mock()
    j = job(draft=sql, question="List users")
    rec = h12.predict(client, "model", **j)
    assert rec == dict(route=route, sql=sql, review={}, decision="skipped")
    client.chat.completions.create.assert_not_called()


def test_two_calls_with_grounding(tmp_path, monkeypatch):
    db = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(
            "CREATE TABLE events(kind TEXT); INSERT INTO events VALUES('abc');"
        )
    monkeypatch.setattr(
        h12.induction, "describe", lambda *_: {"descriptions": {"c0": "Event category"}}
    )

    def response(obj):
        res = Mock()
        res.choices = [Mock(finish_reason="stop")]
        res.choices[0].message.content = json.dumps(obj)
        return res

    client = Mock()
    create = client.chat.completions.create
    create.side_effect = [
        response({"sql": "SELECT count(*) FROM events e WHERE e.kind IN ('other')"}),
        response(
            review(
                "SELECT count(*) FROM events e WHERE e.kind='ABC'",
                issue="filter",
                source="question",
                field="",
                quote="ABC",
            )
        ),
    ]
    result = h12.prepare(client, "model", db, tmp_path / "cache")("Count ABC events")
    assert result["rows"] == [(1,)] and "'abc'" in result["sql"]
    assert result["route"] == "filter" and result["decision"] == "repaired"
    assert create.call_count == 2 and not create.call_args.kwargs["store"]
    assert set(json.loads(create.call_args.kwargs["messages"][1]["content"])) == {
        "schema",
        "question",
        "draft",
        "dialect",
        "reference_time",
        "entries",
        "evidence",
    }


def test_local_receipt_cannot_impersonate_a_review():
    from hashlib import sha256
    from research import h12 as run

    j = job(draft=None)
    raw = json.dumps(j)
    rec = dict(
        h12.predict(None, "model", **j),
        arm="h12",
        ordinal=0,
        job=sha256(raw.encode()).hexdigest(),
    )
    run.verify(rec, 0, raw)
    with pytest.raises(ValueError, match="Local record drift"):
        run.verify(dict(rec, response_id="mock"), 0, raw)


def test_h12_tables():
    from research import h12_tables as t

    metrics, comparisons, usage, decisions, issues, routes = t.verify()
    assert sum(x["n"] for x in metrics if x["arm"] == "h12") == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h10" for x in primary)
    assert (
        sum(x["calls"] for x in usage)
        == sum(x["total"] for x in routes if x["route"] in h12.ACTIVE)
        == 420
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for key in ("gains", "losses", "refusal_gains", "refusal_losses"):
            assert sum(x[key] for x in table) == sum(x[key] for x in primary)
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["input"] = "42"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)


def test_skipped_sqlite_scoring_has_no_provider_call(tmp_path):
    from types import SimpleNamespace
    from healthbench import score
    from research.h12_score import scoring_input

    path = tmp_path / "sample.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("CREATE TABLE demo(x INT);")
    case = SimpleNamespace(
        gold=None, db=path, difficulty="easy", key="mock", dataset="spider"
    )
    receipt = h12.predict(None, "model", **job(draft=None))
    result = score.evaluate(case, scoring_input(receipt))
    assert result["status"] == "correct_abstention"
    assert result["elapsed_s"] == 0 and result["usd"] is None
    assert "model" not in receipt and "usage" not in receipt


def test_exists_inner_filter_can_change_but_not_projection():
    draft = "SELECT EXISTS(SELECT 1 FROM orders WHERE opened >= '2025-01-01')"
    j = job(draft=draft)
    correction = draft.replace("opened", "closed")
    assert h12.decide(review(correction), j, "time")["decision"] == "repaired"
    assert (
        h12.decide(review(correction.replace("SELECT 1", "SELECT 2")), j, "time")[
            "decision"
        ]
        == "protected"
    )
