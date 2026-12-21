from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import h10
from healthbench.linking import semantic_catalog as catalog


@pytest.mark.parametrize("table", ["events", "shipments"])
def test_persistent_provenance(tmp_path, monkeypatch, table):
    db = tmp_path / "db.sqlite"
    cache = tmp_path / "cache"
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(
            f"CREATE TABLE {table}(kind TEXT); INSERT INTO {table} VALUES('abc'),('abc'),(NULL);"
        )
    induced = Mock(return_value={"descriptions": {"c0": "Tentative meaning"}})
    monkeypatch.setattr(h10.induction, "describe", induced)
    client = Mock()
    response = client.chat.completions.create.return_value
    response.choices = [Mock(finish_reason="stop")]
    response.choices[0].message.content = json.dumps(
        {"sql": f"SELECT COUNT(*) FROM {table} e WHERE e.kind='ABC'"}
    )
    doc = {
        "tables": {table: {"columns": {"kind": "Event category", "missing": "Secret"}}}
    }
    args = (client, "model", db, cache, doc)
    field = table + ".kind"
    result = h10.prepare(*args, confirmed={field: "Session meaning"})(
        "Which session meaning?"
    )
    assert result["rows"] == [(2,)]
    assert result["provenance"][field]["confirmed"] == "Session meaning"
    assert client.chat.completions.create.call_count == 1
    (path,) = cache.glob("*.json")
    raw = path.read_text()
    assert all(t not in raw for t in ("Session", "Secret", "abc", "Which"))
    assert "Tentative meaning" in raw
    assert path.stat().st_mode & 0o077 == 0
    response.choices[0].message.content = '{"sql":null}'
    ask = h10.prepare(*args)
    result = ask("Which category?")
    assert result["status"] == "abstained"
    entry = result["provenance"][field]
    assert entry["documented"] == "Event category" and "inferred" not in entry
    assert entry["declared"] == "TEXT"
    induced.assert_called_once()
    path.write_text(raw.replace("Event category", "Changed"))
    with pytest.raises(ValueError, match="drift"):
        h10.prepare(*args)
    path.write_text(raw)
    assert (
        "inferred" in h10.prepare(*args[:-1])("Tentative meaning")["provenance"][field]
    )
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(f"INSERT INTO {table} VALUES('xyz');")
    with pytest.raises(ValueError, match="snapshot"):
        ask("category")
    h10.prepare(*args)
    assert induced.call_count == 3


def test_catalog_fallback_and_bounded_facts(monkeypatch):
    predict = Mock(return_value={"sql": None})
    monkeypatch.setattr(h10.combined, "predict", predict)
    h10.predict(
        None,
        "model",
        ddl="ddl",
        question="q",
        reference_time=None,
        evidence={},
        entries={},
    )
    predict.assert_called_once_with(None, "model", "ddl", "q", None, {})
    assert (
        catalog.observe([10, False, {"c": [6, 0.2]}], "c")
        == "prefix, repeats, has nulls"
    )
    assert catalog.observe([10, True, {"c": [10, 0]}], "c") == "snapshot, all distinct"
    assert catalog.observe([10, False, {"c": [0, 1]}], "c") is None


def test_catalog_restricts_scope_and_isolates_versions(tmp_path):
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript("CREATE TABLE x(code TEXT); CREATE TABLE y(code TEXT);")
        produce = Mock(return_value=({"tables": {}}, {}))
        doc = {
            "tables": {
                "x": {"columns": {"code": "SELECT records"}},
                "y": {"columns": {"code": "Private"}},
            }
        }
        opts = dict(
            snapshot="db", model="m", documented=doc, produce=produce, revision="r"
        )
        first, payload = catalog.materialize(tmp_path, conn, {"x": ["code"]}, **opts)
        assert set(payload["facts"]) == {"x", "x.code"}
        assert catalog.Catalog(conn, {"x": ["code"]}, payload).lookup("code") == {}
        second, _ = catalog.materialize(tmp_path, conn, {"y": ["code"]}, **opts)
        assert second != first
        opts["model"] = "m2"
        third, _ = catalog.materialize(tmp_path, conn, {"x": ["code"]}, **opts)
        assert first != third
        with pytest.raises(ValueError, match="Schema"):
            catalog.materialize(tmp_path, conn, {"x": ["unknown"]}, **opts)


def test_h10_paired_tables():
    from research import h10_tables as tables

    metrics, contrasts, usage, coverage, sources = tables.verify()
    assert sum(int(x["n"]) for x in metrics if x["arm"] == "h10") == 514
    assert sum(int(x["calls"]) for x in usage) == 600
    assert len([x for x in contrasts if x["p_holm"]]) == 6
    assert sum(x["total"] for x in coverage) == 600
    assert sum(x["questions"] for x in sources if x["source"] == "declared") == 581
    results = tables.rows(tables.STUDY / "paired.csv")
    results[0]["declared"] = "13"
    with pytest.raises(ValueError, match="Inconsistent"):
        tables.combine(results)
