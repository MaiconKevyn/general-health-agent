from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace

import pytest

from research import h20
from research.ablation_runner import store


def example(db, table="events", alternative="destination", size=8):
    db.execute(f"CREATE TABLE {table} (origin TEXT, {alternative} TEXT)")
    db.executemany(
        f"INSERT INTO {table} VALUES (?,?)",
        [("east", "west")] * size + [("west", "east")] * size,
    )
    facts = {
        f"{table}.{name}": dict(declared="TEXT", inferred=name)
        for name in ("origin", alternative)
    }
    return (
        f"Count by {alternative} west",
        "SQLite",
        f"SELECT origin FROM {table} WHERE origin = 'west'",
        facts,
        dict(edges=[], grain={}),
    )


def review(job, quote, source="question"):
    def create(**kw):
        assert kw["store"] is False
        payload = json.loads(kw["messages"][1]["content"])
        assert set(payload) == {"question", "dialect", "draft", "alternatives"}
        assert "east" not in str(payload)
        return store.response(
            dict(
                store.simulated(kw),
                content=json.dumps(dict(choice=1, source=source, quote=quote)),
            )
        )

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )
    return h20.review(job, client, "simulation")


@pytest.mark.parametrize(
    ("table", "field"), [("events", "destination"), ("deliveries", "recipient")]
)
def test_comparable_counts_but_different_rows(table, field):
    with closing(sqlite3.connect(":memory:")) as db:
        args = example(db, table, field)
        job = h20.prepare(db, *args)
        assert job["tests"] == ["supported"]
        assert (
            review(job, field)["sql"]
            == f"""SELECT origin FROM {table} WHERE "{field}" = 'west'"""
        )
        for q, s in (
            ("west", "question"),
            (field, "documented"),
            ("unknown", "question"),
        ):
            assert review(job, q, s)["sql"] == args[2]


def test_skip_uninformative_and_fail_closed():
    with closing(sqlite3.connect(":memory:")) as db:
        q, d, sql, f, g = example(db, size=4)

        def run(draft):
            job = h20.prepare(db, q, d, draft, f, g)
            assert h20.review(job, None, "simulation")["sql"] == draft
            return job["tests"]

        assert run(sql) == ["unsupported"]
        assert run(None) == []
        assert run(sql.replace("origin =", "lower(origin) =")) == ["out_of_scope"]
        assert run(sql + "; DROP TABLE events") == []
        db.execute("UPDATE events SET origin='west',destination='west'")
        assert run(sql) == ["indistinct"]
        db.execute("DROP TABLE events")
        assert run(sql) == ["failed"]
        f["events.origin"]["documented"] = "forbidden"
        with pytest.raises(ValueError, match="knowledge"):
            run(sql)


def test_duckdb_bound_constants():
    duckdb = pytest.importorskip("duckdb")
    with duckdb.connect() as db:
        q, _, sql, f, g = example(db)
        job = h20.prepare(db, q, "DuckDB", sql, f, g)
        assert job["tests"] == ["supported"]
        assert h20.prepare(
            db,
            q,
            "DuckDB",
            sql.replace("= 'west'", "IN ('west','x''; DROP TABLE events;--')"),
            f,
            g,
        )["tests"] == ["supported"]
        assert db.execute("SELECT count(*) FROM events").fetchone() == (16,)


def test_range_uses_both_bounds_and_rejects_disjunction():
    with closing(sqlite3.connect(":memory:")) as db:
        q, d, _, f, g = example(db)
        query = "SELECT origin FROM events WHERE origin >= 'v' AND origin < 'z'"
        job = h20.prepare(db, q, d, query, f, g)
        assert job["tests"] == ["supported"]
        assert review(job, "destination")["sql"].count('"destination"') == 2
        for unsafe in (query.replace("AND", "OR"), query.replace("'z'", "'w'")):
            assert not h20.prepare(db, q, d, unsafe, f, g)["choices"]
