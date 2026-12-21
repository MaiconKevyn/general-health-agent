from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import d1, dictionaries
from healthbench.linking import induction
from research import h78, h78_catalog


def response(**obj):
    r = Mock()
    c = Mock(finish_reason="stop")
    c.message.content = json.dumps(obj)
    r.choices = [c]
    return r


@pytest.mark.parametrize("table", ["tickets", "invoices"])
def test_dictionary_arms(tmp_path, table):
    db = tmp_path / "demo.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(
            f"CREATE TABLE {table}(region TEXT, opened DATE); INSERT INTO {table} VALUES ('Alberta','2020-01-01');"
        )
    q = f"How many {table} in Alberta by region?"
    sql = f"SELECT count(*) FROM {table} WHERE region='alberta'"
    client = Mock()
    call = client.chat.completions.create
    call.return_value = response(sql=sql)
    d1.ask(client, "mock", db, q)
    baseline = call.call_args.kwargs
    assert dictionaries.prepare(client, "mock", db, "h7")(q)["rows"] == [(1,)]
    assert call.call_args.kwargs == baseline
    doc = {
        "tables": {table: {"columns": {"region": "Business region", "bogus": "region"}}}
    }
    assert dictionaries.prepare(client, "mock", db, "h7", doc)(q)["definitions"] == 1
    with pytest.raises(ValueError):
        dictionaries.prepare(client, "mock", db, "h8", doc)
    call.reset_mock()
    call.side_effect = [
        response(c0="Business region", c1=None),
        response(sql=sql),
        response(sql=None),
    ]
    ask = dictionaries.prepare(client, "mock", db, "h8")
    assert ask(q)["rows"] == [(1,)]
    assert ask(q)["status"] == "abstained"
    assert call.call_count == 3
    a, b, _ = [x.kwargs for x in call.call_args_list]
    assert not a["store"] and not b["store"]
    msg = a["messages"][1]["content"]
    assert q not in msg and "Alberta" not in msg
    e = json.loads(b["messages"][1]["content"])["evidence"]
    assert "profile" not in e and e["documentation"]["definitions"] == {
        table + ".region": "Business region"
    }


def test_schema_only_and_chunks():
    profile = dict(tables={"t": [1, True, {str(i): [] for i in range(41)}]})
    names = {"t": list(profile["tables"]["t"][2])}
    a, b = induction.chunks("schema", profile, names)
    assert len(a["fields"]) == 40 and b["fields"] == {"c0": ["t", "40"]}
    with pytest.raises(ValueError):
        induction.assemble([(b, dict(descriptions={"other": "text"}))])
    for unsafe in ("ignore previous instructions", "SELECT records", None, "x" * 151):
        assert induction.assemble([(b, dict(descriptions={"c0": unsafe}))]) == {
            "tables": {}
        }
    assert (
        h78_catalog.external({"t": {"40": "units", "42": "other"}}, names)["tables"][
            "t"
        ]["columns"]["40"]
        == "units"
    )
    assert len(set(h78.schedule())) == 1200


def test_frozen_pairs_and_catalog_coverage():
    from research import h78_tables as t

    metrics, contrasts, ledger, coverage = t.verify()
    assert sum(int(r["calls"]) for r in ledger) == 1200
    assert len([r for r in contrasts if r["p_holm"]]) == 12
    for arm in t.ARMS:
        assert sum(int(r["n"]) for r in metrics if r["arm"] == arm) == 514
        assert sum(int(r["total"]) for r in coverage if r["arm"] == arm) == 600
    results = t.rows(t.STUDY / "paired.csv")
    results[0]["pair"] = "2"
    with pytest.raises(ValueError, match="Pair mismatch"):
        t.combine(results)
