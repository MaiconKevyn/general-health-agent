from collections import Counter
from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import h14, h16
from healthbench.linking import cardinality, induction


def test_scoped_evidence():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
        CREATE TABLE accounts(id TEXT PRIMARY KEY);
        CREATE TABLE sales(account_id TEXT REFERENCES accounts(id), line INT, PRIMARY KEY(account_id,line));
        CREATE TABLE payments(account_id TEXT);
        CREATE TABLE unrelated(account_id TEXT);
        """)
        for i in range(12):
            token = "secretValue" + str(i)
            db.execute("INSERT INTO accounts VALUES(?)", (token,))
            for j in range(2):
                db.execute("INSERT INTO sales VALUES(?,?)", (token, j))
                db.execute("INSERT INTO payments VALUES(?)", (token,))
        names = induction.columns(db, ["sales", "accounts", "payments"])
        profile = cardinality.discover(db, names)
        assert "secretValue" not in json.dumps(profile)
        assert "unrelated" not in json.dumps(profile)
        assert profile["primary"]["sales"] == ["account_id", "line"]
        assert {e["observed"] for e in profile["edges"]} == {
            "many_to_one",
            "many_to_many",
        }
        assert len(cardinality.select(profile, {}, "Which accounts?")["links"]) == 2
        db.execute("ALTER TABLE payments ADD COLUMN fee REAL")
        with pytest.raises(ValueError, match="Schema drift"):
            cardinality.discover(db, names)


def test_multiplicity_requires_shared_keys():
    a = Counter(range(12))
    b = Counter(range(12))
    b.update([1, 2])
    assert cardinality.multiplicity(a, b) == "one_to_many"
    assert cardinality.multiplicity(a, Counter(range(4, 20))) == "unknown"
    b[1] = 1
    b[2] = 1
    b[999] = 42
    assert cardinality.multiplicity(a, b) == "one_to_one"


def response(**obj):
    res = Mock()
    res.choices = [Mock(finish_reason="stop")]
    res.choices[0].message.content = json.dumps(obj)
    return res


def test_plan_and_sql_then_h14(tmp_path, monkeypatch):
    path = tmp_path / "demo.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE orders(opened DATE, closed DATE);INSERT INTO orders VALUES('2024-01-01','2025-02-01');"
        )
    monkeypatch.setattr(
        h16.induction,
        "describe",
        lambda *_: {"descriptions": {"c0": "Opening date", "c1": "Closing date"}},
    )
    client = Mock()
    create = client.chat.completions.create
    plan = dict(
        input_unit="order",
        identity=[],
        output_grain="overall",
        joins=[],
        strategy="direct",
        group_stages=[[]],
    )
    create.side_effect = [
        response(
            plan=plan, sql="SELECT COUNT(*) FROM orders WHERE opened >= '2025-01-01'"
        ),
        response(choice=1, source="documented", quote="Accounting date"),
    ]
    result = h16.prepare(
        client,
        "model",
        path,
        tmp_path / "cache",
        external={"tables": {"orders": {"columns": {"closed": "Accounting date"}}}},
    )("How many orders in 2025?")
    assert (
        result["decision"] == "repaired"
        and result["rows"] == [(1,)]
        and result["plan"] == plan
    )
    first, second = [x.kwargs for x in create.call_args_list]
    assert not first["store"] and not second["store"]
    assert list(first["response_format"]["json_schema"]["schema"]["properties"]) == [
        "plan",
        "sql",
    ]
    assert second["response_format"] == h14.h13.contract()
    assert "plan" not in json.loads(second["messages"][1]["content"])


def test_invalid_pair_and_abstention():
    context = dict(
        dialect="DuckDB",
        question="How many?",
        reference_time=None,
        entries={},
        evidence={},
        ddl="schema",
    )
    profile = dict(fields={}, primary={}, keys=[], edges=[])
    with pytest.raises(ValueError):
        h16.prepare_job(dict(context, gold="private"), profile)
    job = h16.prepare_job(context, profile)
    c = Mock()
    c.chat.completions.create.side_effect = [
        response(plan=None, sql="SELECT 1"),
        response(plan=None, sql=None),
    ]
    assert h16.predict(c, "model", **job)["invalid"]
    first = h16.predict(c, "model", **job)
    assert first["sql"] is None and "invalid" not in first
    assert (
        "DuckDB" in c.chat.completions.create.call_args.kwargs["messages"][0]["content"]
    )
    review = h16.review_job(job, first, {}, dict(grain={}, edges=[]))
    assert h14.predict(None, "model", **review)["decision"] == "skipped"


def test_shared_domain_without_id_suffix():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE tickets(ref TEXT,label TEXT); CREATE TABLE costs(ref TEXT,label TEXT);"
        )
        for i in range(12):
            db.execute("INSERT INTO tickets VALUES(?,?)", (str(i), str(i)))
            db.executemany("INSERT INTO costs VALUES(?,?)", [(str(i), str(i))] * 2)
        p = cardinality.discover(db, induction.columns(db))
        assert p["edges"] == [
            dict(
                left="costs.ref",
                right="tickets.ref",
                basis="name_overlap",
                observed="many_to_one",
                scope="snapshot",
            )
        ]


def test_checkpoint_pairs_review_to_its_own_plan(tmp_path):
    from research import h16 as run

    (tmp_path / "sample").mkdir()
    (tmp_path / "profiles").mkdir()
    profile = dict(fields={}, primary={}, keys=[], edges=[])
    run.freeze(
        tmp_path / "profiles" / "key.json",
        dict(facts={}, graph=dict(grain={}, edges=[]), cardinality=profile),
    )
    context = dict(
        dialect="SQLite",
        question="How many?",
        reference_time=None,
        entries={},
        evidence={},
        ddl="schema",
    )
    raw = json.dumps(dict(h16.prepare_job(context, profile), catalog_id="key"))
    draft = run.stamp(
        dict(
            sql=None,
            plan=None,
            tier="default",
            model=run.sihrd9.MODEL,
            response_id="mock",
        ),
        0,
        "h16draft",
        raw,
    )
    run.freeze(run.h10.path(tmp_path, "sample", 0, "h16draft"), draft)
    first, job, serialized = run.review_input(tmp_path, "sample", 0, raw)
    rec = run.stamp(h14.predict(None, "model", **job), 0, "h16", serialized, first)
    assert run.verify(tmp_path, "sample", 0, raw, rec) == draft
    with pytest.raises(ValueError, match="Unpaired generation"):
        run.verify(tmp_path, "sample", 0, raw, dict(rec, draft_hash="wrong"))
    with pytest.raises(ValueError, match="Local record drift"):
        run.verify(tmp_path, "sample", 0, raw, dict(rec, sql="SELECT 1"))


def test_h16_tables():
    from research import h16_tables as t

    (
        metrics,
        comparisons,
        usage,
        decisions,
        issues,
        routes,
        strategies,
        drafts,
        overall,
    ) = t.verify()
    ref = next(x["accepted"] for x in overall if x["arm"] == "h16")
    assert all(x["accepted"] + x["h16_gains"] - x["h16_losses"] == ref for x in overall)
    mine = [r for r in metrics if r["arm"] == "h16"]
    assert sum(x["n"] for x in mine) == 514
    primary = [x for x in comparisons if x["p_holm"]]
    assert len(primary) == 6 and all(x["control"] == "h14" for x in primary)
    assert sum(x["calls"] for x in usage if x["arm"] == "h16draft") == 600
    assert sum(x["calls"] for x in usage if x["arm"] == "h16review") == sum(
        x["reviewed"] for x in drafts
    )
    assert sum(x["accepted"] for x in mine) == sum(
        x["initial_accepted"] + x["gains"] - x["losses"] for x in drafts
    )
    for table in (decisions, issues, routes, strategies):
        assert sum(x["total"] for x in table) == 600
        for key in ("gains", "losses"):
            assert sum(x[key + "_vs_h14"] for x in table) == sum(
                x[key] for x in primary
            )
    pairs = t.rows(t.STUDY / "paired.csv")
    next(x for x in pairs if x["decision"] == "skipped")["review_input"] = "1"
    with pytest.raises(ValueError, match="Invalid activation"):
        t.combine(pairs)
    pairs = t.rows(t.STUDY / "paired.csv")
    pairs[0]["links"] = "9"
    with pytest.raises(ValueError, match="Invalid planning profile"):
        t.combine(pairs)
