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


def test_failure_still_yields_paired_judgments():
    from ablation.investigate import observe

    class Limited:
        dialect = "SQLite"

        def execute(self, query, timeout):
            assert timeout == 30
            raise TimeoutError("no sensitive diagnostics")

    plan = dict(tool="inspect_column", A="x", B="x", hypothesis="test")
    sql = "SELECT x FROM t"
    value = observe(Limited(), [sql] * 2, plan)
    assert value["status"] == "unavailable" and "sensitive" not in str(value)
    context = dict(
        question="How many?",
        A={"sql": sql},
        B={"sql": sql},
        differences=["projection"],
        dialect="SQLite",
    )
    seen = {}

    def ask(stage, req):
        seen[stage] = json.loads(req["messages"][1]["content"])
        if stage == "plan":
            return plan
        return None

    result = decisions("test", context, False, ask, lambda p: value)
    assert set(result.values()) == {"invalid"}
    assert seen["investigation-v1"] == dict(
        seen["investigation-control"], observation={"status": "unavailable"}
    )


def test_decode_rejects_fields_outside_scope(provider):
    req = inv.request("test", "plan", {}, dict(field=["x", "y"]))
    assert inv.decode(provider(dict(field="y")).create(**req), req) == dict(field="y")
    for bad in (dict(field="z"), dict(field="x", extra="y"), "not json"):
        assert inv.decode(provider(bad).create(**req), req) is None


def test_public_pairs_coverage_and_usage():
    from decimal import Decimal
    from ablation import report
    from ablation.investigation_review import BASE, CONTROL, ACTIVE

    runs = {r.name: r for r in report.load()}
    old, trial = runs["development"], runs["investigation"]
    coverage = report.read(report.RESULTS / "investigation/coverage.csv")
    probes = report.read(report.RESULTS / "investigation/probes.csv")
    for d in report.DATASETS:
        for arm in (BASE, "d1", "h21"):
            assert trial.cells[d, arm] == old.cells[d, arm]
        for arm in (ACTIVE, CONTROL):
            assert len(trial.cells[d, arm]) == 100
            for q, r in trial.cells[d, arm].items():
                assert any(
                    dict(r, config=k) == old.cells[d, k][q] for k in (BASE, "d1")
                )
        _, _, ex, refused = trial.pair(d, ACTIVE, CONTROL)
        assert all(a == b for a, b in refused.values())
        row = next(r for r in coverage if r["dataset"] == d)
        count = next(r for r in probes if r["dataset"] == d and r["tool"] == "all")
        assert (
            int(count["pairs"])
            == int(row["eligible"])
            == sum(int(row[k]) for k in ("unavailable", "suppressed", "band"))
        )
        assert int(row["only_one"]) == int(row["eligible"]) - sum(
            int(row[k]) for k in ("both_right", "both_wrong", "unanswerable")
        )
        assert int(count["gains"]) == list(ex.values()).count((1, 0))
        assert int(count["losses"]) == list(ex.values()).count((0, 1))
        assert int(row["active_on_unique"]) - int(row["control_on_unique"]) == int(
            count["gains"]
        ) - int(count["losses"])
    assert sum(int(r["eligible"]) for r in coverage) == 89
    cost = report.read(report.RESULTS / "investigation/usage.csv")
    assert sum(int(r["calls"]) for r in cost) == 267
    registration = next(
        r
        for r in report.read(report.RESULTS / "runs.csv")
        if r["run"] == "investigation"
    )
    assert (
        sum(Decimal(r["usd"]) for r in cost)
        == Decimal(registration["usd"])
        < Decimal("0.25")
    )
