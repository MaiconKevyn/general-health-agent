from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import d1, h9, database
from healthbench.linking import probes
from healthbench.linking.induction import columns


def spec(k, t, c, u="", d=""):
    return dict(kind=k, table=t, column=c, other_table=u, other_column=d)


@pytest.mark.parametrize("engine", ["sqlite", "duckdb"])
def test_qualitative_checks(engine):
    db = (
        sqlite3.connect(":memory:")
        if engine == "sqlite"
        else pytest.importorskip("duckdb").connect()
    )
    with closing(db):
        db.execute(
            "CREATE TABLE events(id INTEGER, person INTEGER, start_day INTEGER,end_day INTEGER)"
        )
        db.execute("CREATE TABLE people(ref INTEGER)")
        db.executemany(
            "INSERT INTO events VALUES(?,?,?,?)",
            [(i, i // 2, i, i + 1) for i in range(40)],
        )
        db.executemany("INSERT INTO people VALUES(?)", [(i // 2,) for i in range(24)])
        tests = [
            spec("grain", "events", "person"),
            spec("dependency", "events", "person", "events", "id"),
            spec("join", "events", "person", "people", "ref"),
            spec("order", "events", "start_day", "events", "end_day"),
        ]
        result = probes.inspect(db, columns(db, ["events", "people"]), tests)
        g, d, j, o = [f["observations"] for f in result["facts"]]
        assert g["non_null_key"] == "repeated" and d["multiple_values_per_key_observed"]
        assert j["missing_target"] and j["multiple_targets_observed"]
        assert o["observed_order"] == "left_le_right"


def test_scope_and_support(tmp_path):
    path = tmp_path / "other.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            'CREATE TABLE "order"(x TEXT); INSERT INTO "order" VALUES ("private"); CREATE TABLE hidden(z INTEGER);'
        )
    with closing(database.connect(path)) as db:
        names = columns(db, ["order"])
        one = spec("grain", "order", "x")
        for invalid in [
            spec("join", "order", "x", "hidden", "z"),
            spec("grain", "order", 'x" FROM hidden --'),
            dict(one, sql="drop table hidden"),
            spec("order", "order", "x", "order", "x"),
        ]:
            assert probes.resolve(invalid, names) is None
        r = probes.inspect(db, names, [one, one, {}, None, one])
        assert r["sparse"] == 1 and r["rejected"] == 4 and not r["facts"]
        assert "private" not in str(r)


def mock(**obj):
    res = Mock()
    c = Mock(finish_reason="stop")
    c.message.content = json.dumps(obj)
    res.choices = [c]
    return res


def test_h9_no_facts_repeats_d1(tmp_path):
    path = tmp_path / "shop.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE store(city TEXT);INSERT INTO store VALUES ('London');"
        )
    client = Mock()
    q = "How many stores are in London?"
    sql = "SELECT count(*) FROM store WHERE city='london'"
    call = client.chat.completions.create
    call.side_effect = [
        mock(sql=sql),
        mock(tests=[]),
        mock(sql=sql),
        mock(tests=[{}] * 5),
        mock(sql=None),
    ]
    d1.ask(client, "mock", path, q)
    result = h9.ask(client, "mock", path, q)
    assert result["rows"] == [(1,)]
    a, b, c = [x.kwargs for x in call.call_args_list]
    assert a == c and not b["store"]
    assert set(json.loads(b["messages"][1]["content"])) == {
        "question",
        "schema",
        "dialect",
    }
    bad = h9.ask(client, "mock", path, q)
    assert bad["invalid_plan"] and bad["status"] == "abstained"


def test_plan_receipt_and_resume(tmp_path, monkeypatch):
    from argparse import Namespace
    from hashlib import sha256
    from research import h9 as run
    from healthbench.run import freeze, read

    path = tmp_path / "demo.db"
    with closing(sqlite3.connect(path)) as db:
        db.execute("create table demo(x INT)")
        db.executemany("INSERT INTO demo VALUES(?)", [(i,) for i in range(20)])
        db.commit()
    name = "fixture"
    (tmp_path / name).mkdir()
    raw = json.dumps(
        dict(
            ddl=database.schema(path),
            dialect="SQLite",
            question="Count entries",
            reference_time=None,
            evidence={"candidate_database_values": []},
        )
    )
    monkeypatch.setattr(run, "load", lambda _: {name: [raw]})
    monkeypatch.setattr(run, "schedule", lambda: [(name, 0)])
    monkeypatch.setattr(run.h1, "DATASETS", (name,))
    monkeypatch.setattr(run.sihrd9, "verify", lambda *_: None)
    monkeypatch.setattr(run.sample_sets, "load", lambda *_: ([Namespace(db=path)], [0]))
    item = run.raw_job(tmp_path, name, 0, "plan", raw)
    assert set(json.loads(item)) == {"ddl", "question", "dialect"}
    plan = run.path(tmp_path, name, 0, "plan")
    freeze(
        plan,
        dict(
            arm="plan",
            ordinal=0,
            model=run.sihrd9.MODEL,
            tier="default",
            response_id="mock",
            job=sha256(item.encode()).hexdigest(),
            tests=[spec("grain", "demo", "x")],
        ),
    )
    freeze(tmp_path / "plan.json", run.stamp(tmp_path, "plan"))
    args = Namespace(out=tmp_path, source=None, db=None, base=None)
    run.probe(args)
    run.probe(args)
    record = read(run.path(tmp_path, name, 0, "checks"))
    assert record["facts"][0]["observations"]["non_null_key"] == "unique_in_sample"
    call = json.loads(run.raw_job(tmp_path, name, 0, "h9", raw))
    assert call.pop("facts") == record["facts"] and call == json.loads(raw)
    plan.write_text("{}")
    with pytest.raises(ValueError, match="Changed plan"):
        run.probe(args)


def test_h9_paired_tables():
    from research import h9_tables as tables

    metrics, contrasts, usage, coverage, probes = tables.verify()
    assert sum(int(x["n"]) for x in metrics if x["arm"] == "h9") == 514
    assert sum(int(x["calls"]) for x in usage) == 1200
    assert len([x for x in contrasts if x["p_holm"]]) == 6
    assert sum(x["total"] for x in coverage) == 600
    assert sum(x["facts"] for x in probes) == 655
    results = tables.rows(tables.STUDY / "paired.csv")
    results[0]["requested"] = "5"
    with pytest.raises(ValueError, match="Inconsistent"):
        tables.combine(results)
