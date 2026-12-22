from contextlib import closing
import sqlite3
import json
from unittest.mock import Mock

import pytest
from healthbench import h14
from healthbench.linking import induction, relations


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


def test_end_to_end_preserves_projection(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("CREATE TABLE orders(opened DATE,closed DATE);")
        db.executemany(
            "INSERT INTO orders VALUES(?,?)",
            [(f"2024-01-{i:02}", f"2025-01-{i:02}") for i in range(1, 13)],
        )
        db.commit()
    monkeypatch.setattr(
        h14.induction,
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
    result = h14.prepare(
        client,
        "model",
        path,
        tmp_path / "cache",
        external={"tables": {"orders": {"columns": {"closed": "Accounting date"}}}},
    )(job()["question"])
    assert result["rows"] == [(12,)] and result["decision"] == "repaired"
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
        "relations",
    }
    assert (
        "sql"
        not in create.call_args.kwargs["response_format"]["json_schema"]["schema"][
            "properties"
        ]
    )

    assert payload["relations"]["edges"][0]["kind"] == "not_after"


def test_profiles_are_bounded_and_private(tmp_path, monkeypatch):
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
        CREATE TABLE catalog(category TEXT PRIMARY KEY, label TEXT);
        CREATE TABLE events(category TEXT REFERENCES catalog(category), class TEXT);
        CREATE TABLE logs(category TEXT);
        """)
        for i in range(12):
            value = "customRawToken" + str(i)
            db.execute("insert into catalog values(?,?)", (value, "label" + str(i)))
            db.execute("insert into logs values(?)", (value,))
            db.executemany("insert into events values(?,?)", [(value, str(i % 2))] * 2)
        names = induction.columns(db)
        graph = relations.materialize(tmp_path, db, names, "snapshot")
        profile = relations.relevant(
            graph, [dict(current="events.category", alternative="logs.category")]
        )
        assert {e["kind"] for e in profile["edges"]} >= {
            "declared_lookup",
            "possible_lookup",
            "determines",
            "possible_label",
        }
        assert profile["grain"]["events.category"]["pattern"] == "repeated"
        path = next(tmp_path.glob("*.json"))
        assert "customRawToken" not in path.read_text()
        monkeypatch.setattr(relations, "discover", lambda *_: pytest.fail("cache miss"))
        assert relations.materialize(tmp_path, db, names, "snapshot") == graph
        payload = json.loads(path.read_text())
        payload["graph"]["edges"] = []
        path.write_text(json.dumps(payload))
        with pytest.raises(ValueError, match="cache drift"):
            relations.materialize(tmp_path, db, names, "snapshot")


def test_no_spurious_evidence():
    assert not relations.dependency(range(20), range(20))
    assert not relations.dependency(list(range(10)) * 2, list(range(19)) + [0])
    assert not relations.dependency(list(range(10)) * 2, [1] * 20)
    assert relations.order([1] * 10, [2] * 10) == (True, 10)
    assert not relations.order([1] * 10, [2] * 9 + [None])
    assert not relations.order([1] * 11, [2] * 10 + [0])
    assert not relations.timestamps(["2025-01-01", "2025-02-29"])
    assert not relations.timestamps(["2025-01-01T00:00:00Z"])


@pytest.mark.parametrize("dialect", ["SQLite", "DuckDB"])
def test_observed_order_is_not_a_definition(dialect):
    facts = {
        "orders.opened": dict(declared="DATE", inferred="Start date"),
        "orders.closed": dict(declared="DATE", inferred="End date"),
    }
    graph = dict(
        edges=[
            dict(
                kind="not_after",
                left="orders.opened",
                right="orders.closed",
                scope="prefix",
                support="10-99",
            )
        ],
        grain={},
    )
    j = h14.prepare_job(job(dialect), facts, graph)
    assert j["trigger"] == "order" and len(j["choices"]) == 1
    for source, quote in [("question", "2025"), ("documented", "End date")]:
        decision = h14.decide(dict(choice=1, source=source, quote=quote), j, "order")
        assert decision["sql"] == j["draft"] and decision["decision"] != "repaired"
    for sql in (
        None,
        "SELECT opened FROM orders",
        "SELECT * FROM orders WHERE opened < closed",
    ):
        j = h14.prepare_job(job(dialect, draft=sql), facts, graph)
        assert h14.predict(None, "model", **j)["decision"] == "skipped"
        assert j["relations"] == dict(edges=[], grain={})


def test_h14_tables():
    from research import h14_tables as t

    metrics, comparisons, usage, decisions, issues, routes, evidence = t.verify()
    assert sum(x["questions"] for x in evidence if x["kind"] == "not_after") >= 21
    assert sum(x["n"] for x in metrics if x["arm"] == "h14") == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h13" for x in primary)
    assert (
        sum(x["calls"] for x in usage)
        == sum(x["total"] for x in routes if x["route"] in h14.ACTIVE)
        == 130
    )
    for table in (decisions, issues, routes):
        assert sum(x["total"] for x in table) == 600
        for arm in ("h10", "h13"):
            for key in ("gains", "losses"):
                assert sum(x[key + "_vs_" + arm] for x in table) == sum(
                    x[key] for x in comparisons if x["control"] == arm
                )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["input"] = "42"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)

    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["route"] == "order")["not_after"] = "0"
    with pytest.raises(ValueError, match="Invalid relation profile"):
        t.combine(pairs)


def test_lookup_requires_coverage_and_full_target(monkeypatch):
    monkeypatch.setattr(relations, "LIMIT", 20)
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE source(code INT); CREATE TABLE dimension(code INT);"
        )
        db.executemany("INSERT INTO source VALUES(?)", [(i,) for i in range(20)])
        db.executemany("INSERT INTO dimension VALUES(?)", [(i,) for i in range(18)])
        names = induction.columns(db)

        def has_lookup():
            return any(
                e["left"] == "source.code" and e["kind"] == "possible_lookup"
                for e in relations.discover(db, names)["edges"]
            )

        assert not has_lookup()
        db.execute("INSERT INTO dimension VALUES(18)")
        assert has_lookup()
        db.execute("INSERT INTO dimension VALUES(19),(20)")
        assert not has_lookup()
        db.execute("ALTER TABLE dimension ADD COLUMN label TEXT")
        with pytest.raises(ValueError, match="Schema drift"):
            relations.discover(db, names)
