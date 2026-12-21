import json
from unittest.mock import Mock
from contextlib import closing
import sqlite3

import pytest

from healthbench import database, inference, semantic_ask
from healthbench.linking import coverage

DDL = """CREATE TABLE orders(id INTEGER, code TEXT, region TEXT, y INTEGER);
CREATE TABLE catalog(code TEXT, region TEXT, label TEXT);
CREATE TABLE archive(code TEXT, region TEXT, label TEXT);"""
SQL = "SELECT count(*) FROM orders o JOIN catalog c ON c.code=o.code AND o.region=c.region"


@pytest.fixture
def path(tmp_path):
    p = tmp_path / "demo.sqlite"
    with closing(sqlite3.connect(p)) as db:
        db.executescript(
            DDL
            + """
        INSERT INTO orders VALUES (1,'x','A',2020),(2,'z','A',2021),(3,NULL,'B',2021),(4,'y','B',2022);
        INSERT INTO catalog VALUES ('x','A','live'),('x','B','live'),('y','B','a'),('y','B','b');
        INSERT INTO archive VALUES ('z','A','secret');"""
        )
    return p


def inspect(path, sql=SQL, public=("catalog", "archive")):
    return coverage.inspect(
        sql, DDL, lambda q, t: database.execute(path, q, t), public=public
    )


def test_full_filtered_composite_and_external(path):
    report = inspect(path)
    row = report["checks"][0]
    assert (
        row["rows"],
        row["missing"],
        row["nulls"],
        row["extra"],
        row["covered"],
    ) == (4, 1, 1, 1, 1)
    assert row["supplement"] == "archive"
    assert not inspect(path, public=())["checks"][0]["supplement"]
    for field in ("o.y", "y"):
        clean = inspect(path, SQL + f" WHERE {field}=2020")
        assert clean["checks"][0]["rows"] == 1 and not coverage.feedback(clean)
    assert inspect(path, SQL + " WHERE o.y>0 AND o.id>length(c.label)")["checks"][0][
        "partial"
    ]
    assert (
        inspect(path, "SELECT * FROM orders LEFT JOIN catalog USING(code,region)")[
            "checks"
        ][0]["missing"]
        == 1
    )
    assert not coverage.feedback(inspect(path, SQL + " WHERE o.y=1900"))


def test_skip_unsafe_or_unresolved_and_limit():
    execute = Mock(side_effect=TimeoutError)
    for sql in (
        "DELETE FROM orders",
        SQL + "; DROP TABLE catalog",
        SQL.replace("catalog c", "unknown c"),
        SQL.replace("o.region=c.region", "o.region>c.region"),
        "WITH catalog AS (SELECT * FROM archive) " + SQL,
    ):
        assert not coverage.inspect(sql, DDL, execute)["checks"]
    execute.assert_not_called()
    r = coverage.inspect(SQL, DDL, execute)
    assert not coverage.feedback(r) and r["failures"] == 1


def response(sql):
    choice = Mock(finish_reason="stop")
    choice.message.content = json.dumps(
        dict(dict.fromkeys(inference.DETAILS["f3"]), sql=sql)
    )
    return Mock(choices=[choice])


@pytest.mark.parametrize("risk", [True, False])
def test_live_h3(path, risk):
    client = Mock()
    call = client.chat.completions.create
    draft = SQL if risk else SQL + " WHERE o.y=2020"
    call.side_effect = [response(draft), response(None)]
    result = semantic_ask.ask(client, "mock", path, "How many orders?", variant="h3")
    assert call.call_count == 1 + int(risk)
    assert result["reviewed"] == risk
    if risk:
        review = json.loads(call.call_args.kwargs["messages"][1]["content"])[
            "evidence"
        ]["join_review"]
        assert review["draft_sql"] == SQL
        assert (
            not {"rows", "nulls", "missing", "covered", "extra"}
            & review["findings"][0].keys()
        )
        assert "secret" not in str(review)
        assert result["status"] == "abstained"
    else:
        assert result["rows"] == [(1,)]


def test_h3_paired_metrics():
    from research import h3_tables as tables

    metrics, comparisons, coverage, ledger = tables.verify()
    totals = {(r["dataset"], r["arm"]): r for r in metrics}
    assert len(totals) == 25 and len(comparisons) == 19
    assert sum(bool(r["p_holm"]) for r in comparisons) == 6
    assert sum(r["calls"] for r in ledger if r["stage"] == "draft") == 600
    assert sum(r["calls"] for r in ledger if r["stage"] == "review") == sum(
        r["reviewed"] for r in coverage
    )
    for c in comparisons:
        r = totals[c["dataset"], "h3"]
        ref = totals[c["dataset"], c["control"]]
        assert r["accepted"] - ref["accepted"] == c["gains"] - c["losses"]
        assert r["refused"] - ref["refused"] == c["refusal_gains"] - c["refusal_losses"]
        assert r["missed"] + r["executed"] + r["failures"] == r["n"]


def test_stale_unchanged_h3_score():
    from research import h3_tables as tables

    rows = tables.prior.sem.rows(tables.STUDY / "paired.csv")
    next(r for r in rows if r["changed"] == "0")["draft"] = "tampered"
    with pytest.raises(ValueError, match="Unchanged"):
        tables.combine(rows)


def test_dialect_and_scope():
    runner = Mock(return_value=[(3, 0, 0, 0, 0)])
    ddl = "CREATE TABLE events(city INTEGER, moment DATE);CREATE TABLE cities(id INT);"
    query = "WITH totals AS (SELECT COUNT(*) FROM events e JOIN cities d ON d.id=e.city WHERE YEAR(e.moment)=2020) SELECT * FROM totals"
    result = coverage.inspect(query, ddl, runner, dialect="DuckDB")
    assert result["checks"][0]["filters"] == 1
    assert "2020" in runner.call_args.args[0]
    assert not coverage.feedback(result)
