import json
import sqlite3

import duckdb
import pytest

from ablation.investigate import decisions
from healthbench.components import investigation as inv


@pytest.mark.parametrize("dialect", ["duckdb", "sqlite"])
def test_filtered_population_and_safe_aggregates(dialect, table):
    db = duckdb.connect() if dialect == "duckdb" else sqlite3.connect(":memory:")
    try:
        db.execute(f"create table {table}(person int, day date)")
        db.execute("create table links(person int)")
        db.executemany(
            f"insert into {table} values (?, '2020-01-01')", [(i,) for i in range(20)]
        )
        db.executemany("insert into links values (?)", [(i,) for i in range(20)] * 2)
        queries = [
            f"select count(distinct t.person) from {table} t join links l on t.person=l.person where t.person<{n} group by t.day order by t.day limit 1"
            for n in (10, 20)
        ]
        for tool in inv.TOOLS:
            field = "t.day" if tool == "inspect_time" else "t.person"
            plan = dict(tool=tool, A=field, B=field)
            rows = db.execute(inv.probe_sql(dialect, queries, plan)).fetchall()
            summary = inv.summarize(tool, rows)
            if tool == "compare_filters":
                assert rows == [(10, 20, 10)]
                assert summary["A_only"] == "withheld"
            elif tool == "inspect_time":
                assert rows[0] == (20, 20, 1)
                assert summary["A"]["distinct_months"] == "withheld"
            elif tool in ("inspect_join", "inspect_grain"):
                assert rows[0] == (20, 10, 10, 0)
            else:
                assert rows[0] == (20, 20, 10)
            assert "2020" not in str(summary)
        with pytest.raises(ValueError):
            inv.probe_sql(dialect, queries, dict(plan, A="t.person; SELECT secret"))
        with pytest.raises(ValueError):
            inv.scope("SELECT * FROM links; DROP TABLE links", dialect)
    finally:
        db.close()


def test_nested_select_keeps_where():
    query = "SELECT (SELECT COUNT(DISTINCT x) FROM t WHERE x>0)"
    assert inv.menu(query, "sqlite") == ["x"]
    sql = inv.probe_sql(
        "sqlite", [query] * 2, dict(tool="inspect_column", A="x", B="x")
    )
    assert sql.count("WHERE x > 0") == 2


def test_no_observation_or_decision_reaches_control():
    pair = dict(
        question="How many distinct visitors?",
        clock=None,
        dialect="SQLite",
        base="SELECT COUNT(x) FROM t",
        other="SELECT COUNT(DISTINCT x) FROM t",
        reverse=True,
    )
    signal = dict(schema={}, ordered=False, cardinality="single", unused="private")
    context = inv.options(
        pair, dict(route="review", signals=[signal] * 2, differences=["aggregation"])
    )
    assert "DISTINCT" in context["A"]["sql"]
    requests = {}

    def ask(stage, req):
        assert req["store"] is False
        assert "private" not in str(req)
        requests[stage] = json.loads(req["messages"][1]["content"])
        if stage == "plan":
            return dict(tool="inspect_grain", A="x", B="x", hypothesis="same unit?")
        return dict(choice="A", issue="aggregation", quote="distinct visitors")

    result = decisions(
        "test", context, True, ask, lambda p: dict(summary={"signal": "hidden"})
    )
    assert list(requests) == ["plan", "investigation-control", "investigation-v1"]
    assert requests["investigation-v1"] == dict(
        requests["investigation-control"], observation={"signal": "hidden"}
    )
    assert set(result.values()) == {"switch"}
    assert (
        inv.decide(
            context, dict(choice="A", issue="aggregation", quote="unknown"), True
        )
        == "uncited"
    )
    assert inv.decide(context, dict(choice="tie"), True) == "tie"
    assert inv.decide(context, None, False) == "invalid"
