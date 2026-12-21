import json
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest

from healthbench import h11


def review(**changes):
    return dict(
        dict(
            action="repair",
            issue="time",
            source="documented",
            field="orders.closed",
            quote="accounting date",
            sql="SELECT o.closed FROM orders AS o",
        ),
        **changes,
    )


def decide(proposal, draft="SELECT opened FROM orders", dialect="SQLite"):
    return h11.decide(
        proposal,
        draft=draft,
        dialect=dialect,
        question="Find accounting date",
        entries={"orders.closed": {"documented": "The accounting date"}},
    )


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
def test_confirm_alias_and_recover(dialect):
    assert decide(review(), dialect=dialect)["decision"] == "repaired"
    assert decide(review(), None, dialect)["decision"] == "recovered"
    assert decide(
        review(source="question", field="", action="abstain", sql=None), dialect=dialect
    ) == dict(decision="abstained", sql=None)


@pytest.mark.parametrize(
    "proposal,reason",
    [
        (review(quote="unseen"), "uncited"),
        (review(field="other.closed"), "uncited"),
        (review(source="inferred"), "invalid"),
        (review(sql="DELETE FROM orders"), "unsafe"),
        (review(sql="SELECT closed FROM orders; SELECT 1"), "unsafe"),
        (
            review(sql="SELECT b.closed FROM orders a JOIN other b ON a.id=b.id"),
            "unbound",
        ),
        (review(sql="SELECT 'closed' FROM orders"), "unbound"),
        (review(sql="SELECT opened FROM orders"), "unchanged"),
        (review(source="question", field="", quote="date missing"), "uncited"),
        (None, "invalid"),
    ],
)
def test_fail_closed(proposal, reason):
    assert decide(proposal) == dict(sql="SELECT opened FROM orders", decision=reason)


def test_agent_grounding_after_review(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE events(kind TEXT); INSERT INTO events VALUES('abc');"
        )
    monkeypatch.setattr(
        h11.induction, "describe", lambda *_: {"descriptions": {"c0": "Event category"}}
    )
    client = Mock()

    def response(obj):
        res = Mock()
        res.choices = [Mock(finish_reason="stop")]
        res.choices[0].message.content = json.dumps(obj)
        return res

    create = client.chat.completions.create
    create.side_effect = [
        response({"sql": "SELECT count(*) FROM events"}),
        response(
            review(
                issue="filter",
                source="question",
                field="",
                quote="ABC",
                sql="SELECT count(*) FROM events e WHERE e.kind='ABC'",
            )
        ),
    ]
    ask = h11.prepare(client, "model", path, tmp_path / "cache")
    result = ask("How many ABC events?")
    assert result["decision"] == "repaired" and result["rows"] == [(1,)]
    assert "'abc'" in result["sql"] and "'ABC'" in result["raw_sql"]
    assert create.call_count == 2
    call = create.call_args.kwargs
    assert not call["store"]
    payload = json.loads(call["messages"][1]["content"])
    assert payload["draft"] == result["draft"]
    assert set(payload) == {
        "draft",
        "entries",
        "dialect",
        "evidence",
        "reference_time",
        "schema",
        "question",
    }


def test_review_integrity():
    from hashlib import sha256
    from research import h11 as run

    raw = json.dumps(
        dict(
            draft="SELECT opened FROM orders",
            question="Find accounting date",
            entries={"orders.closed": {"documented": "The accounting date"}},
            dialect="SQLite",
        )
    )
    rec = dict(
        arm="h11",
        model=run.sihrd9.MODEL,
        tier="default",
        response_id="mock",
        ordinal=0,
        job=sha256(raw.encode()).hexdigest(),
        review=review(),
        decision="repaired",
        sql=review()["sql"],
    )
    run.verify(rec, 0, raw)
    with pytest.raises(ValueError, match="Decision drift"):
        run.verify(dict(rec, sql="SELECT 1"), 0, raw)
    with pytest.raises(ValueError, match="context"):
        run.verify(rec, 0, raw + " ")


def test_h11_paired_tables():
    from research import h11_tables as t

    metrics, comparisons, usage, decisions, issues = t.verify()
    assert sum(x["n"] for x in metrics if x["arm"] == "h11") == 514
    assert sum(x["calls"] for x in usage) == 600
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h10" for x in primary)
    for table in (decisions, issues):
        assert sum(x["total"] for x in table) == 600
        for key in ("gains", "losses", "refusal_gains", "refusal_losses"):
            assert sum(x[key] for x in table) == sum(x[key] for x in primary)
    pairs = t.rows(t.STUDY / "paired.csv")
    pairs[0]["decision"] = "recovered"
    pairs[0].update(source="question", issue="role")
    with pytest.raises(ValueError, match="Inconsistent transition"):
        t.combine(pairs)


def test_projection_diagnostic_counts_only_outer_expressions():
    from research.h11_projection import compare

    draft = "WITH x AS (SELECT a,b FROM t) SELECT a FROM x"
    assert compare(draft, "SELECT a, b FROM t", "SQLite") == "more"
    assert compare(draft, "SELECT a FROM t", "DuckDB") == "same"
    assert compare("SELECT (", "SELECT a FROM t", "SQLite") == "unparsed"
