"""Mechanisms must work with unfamiliar relations, names and data."""

from contextlib import closing
import json
import sqlite3

import pytest

from healthbench.linking.discovery import Discovery, PublicIndex, VARIANTS
from research import discovery as study


@pytest.mark.parametrize("engine", ["sqlite", "duckdb"])
@pytest.mark.parametrize(
    "left,right", [("receipts", "warehouses"), ("events", "venues")]
)
def test_independent_discovery(engine, left, right):
    mod = sqlite3 if engine == "sqlite" else pytest.importorskip("duckdb")
    with closing(mod.connect(":memory:")) as db:
        db.execute(f"CREATE TABLE {right}(code TEXT PRIMARY KEY, city TEXT)")
        db.execute(
            f"CREATE TABLE {left}(code TEXT, start_at DATE, end_at DATE, secret TEXT)"
        )
        db.execute("CREATE TABLE ignored(leak TEXT)")
        db.execute(f"INSERT INTO {right} VALUES ('Q840','Riverton')")
        db.executemany(
            f"INSERT INTO {left} VALUES (?,?,?,?)",
            [("Q840", "2019-12-31", "2020-01-02", "CONFIDENTIAL")] * 12,
        )
        data = Discovery.inspect(db, [left, right], [right])
        with pytest.raises(ValueError):
            Discovery.inspect(db, [left], ["ignored"])
    original = {"candidate_database_values": []}
    arms = [data.evidence(v, "Q84.0 Rivertan", original) for v in VARIANTS]
    stats, links, lookup, time, all_data = arms
    assert set(original) == {"candidate_database_values"}
    assert all(len(d) == 2 for d in arms[:-1])
    assert all_data == stats | links | lookup | time
    assert "CONFIDENTIAL" not in json.dumps(all_data) and "ignored" not in json.dumps(
        all_data
    )
    assert stats["profile"]["tables"][left][2]["code"][:3] == [1, 0, 1]
    assert links["relationships"]["declared_primary_keys"][right] == ["code"]
    assert [f"{left}.code", f"{right}.code", 1, True] in next(
        v for v in links["relationships"].values() if isinstance(v, list)
    )
    assert lookup["lookup_candidates_field_value_similarity"] == [
        [right + ".code", "Q840", 1.0]
    ]
    t = time["temporal"]["tables"][left]
    assert t["years"]["end_at"] == [2020, 2020]
    assert t["pair_fractions_lt_eq_gt"] == [["start_at", "end_at", 1, 0, 0]]
    with pytest.raises(ValueError):
        data.evidence("unknown", "anything")


def test_search_collisions_and_typos():
    idx = PublicIndex()
    for v in ("X113", "X-113", "Philadelphia", "a@example.org"):
        idx.add("t.field", v)
    assert len(idx.search("X.113")) == 2
    assert idx.search("Philadelpia")[0][1] == "Philadelphia"
    assert not idx.search("a@example.org")


def test_schedule_and_alignment():
    items = list(study.schedule())
    assert items == list(study.schedule())
    assert len(items) == len(set(items)) == study.N * len(VARIANTS)
    assert {v for _, v in items[:5]} == set(VARIANTS)
    with pytest.raises(ValueError):
        study.verify_record(
            dict(arm="e1", ordinal=1, model=study.adapter.MODEL, response_id="x"),
            0,
            "e1",
        )


@pytest.mark.parametrize("arm", VARIANTS)
def test_online_variants(arm, tmp_path):
    from unittest.mock import Mock
    from healthbench.discover import ask

    path = tmp_path / "example.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE items(sku TEXT PRIMARY KEY);
            INSERT INTO items VALUES ('AB42');
            CREATE TABLE notes(value TEXT);
            INSERT INTO notes VALUES ('restricted');
        """)
    client = Mock()
    choice = Mock(finish_reason="stop")
    choice.message.content = json.dumps(
        {"sql": "SELECT sku FROM items WHERE sku='ab42'"}
    )
    client.chat.completions.create.return_value.choices = [choice]
    result = ask(
        client, "mock", path, "Find AB.42 and restricted", variant=arm, public=["items"]
    )
    client.chat.completions.create.assert_called_once()
    sent = json.loads(
        client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
    )
    assert set(sent) == {"schema", "question", "evidence"}
    assert "restricted" not in json.dumps(sent["evidence"])
    assert result["rows"] == [("AB42",)]
    choice.message.content = '{"sql":null}'
    assert ask(client, "mock", path, "Unknown?", variant=arm)["status"] == "abstained"
    choice.message.content = '{"sql":"DELETE FROM items"}'
    with pytest.raises(sqlite3.DatabaseError):
        ask(client, "mock", path, "Remove items?", variant=arm)


def test_paired_tables():
    from research.discovery_tables import ARMS, LEVELS, metrics, mcnemar, holm

    assert mcnemar(0, 0) == 1
    assert mcnemar(6, 0) == pytest.approx(0.03125)
    assert holm({"a": 0.02, "b": 0.03, "c": 0.2}) == pytest.approx(
        {"a": 0.06, "b": 0.06, "c": 0.2}
    )
    rows = []
    for i in range(400):
        row = dict(pair=i + 1, level=LEVELS[i // 100])
        for arm in ARMS:
            row[arm] = "exato" if i % 2 == 0 else "mismatch"
            row[arm + "_cm"] = 0.5
        rows.append(row)
    rows[0]["e1"] = "timeout"
    rows[1]["e1"] = "superset"
    rows[3]["e1"] = "exato"
    m = metrics(rows)
    a = next(r for r in m if r["arm"] == "e1" and r["level"] == "total")
    assert (a["gains"], a["losses"], a["accepted"], a["exact"], a["timeout"]) == (
        2,
        1,
        201,
        200,
        1,
    )
    assert a["delta_pp"] == "0.25"
    with pytest.raises(ValueError):
        metrics(rows[:-1])
    rows[0]["e1"] = "abstained"
    with pytest.raises(ValueError):
        metrics(rows)


def test_score_cache(monkeypatch):
    from research import discovery_score
    from unittest.mock import Mock

    evaluate = Mock(return_value={"status": "exato"})
    monkeypatch.setattr(discovery_score.evaluator, "evaluate", evaluate)
    monkeypatch.setattr(discovery_score.evaluator, "bill", lambda p: {})
    cache = {}

    def attempt(sql):
        return discovery_score.assess(
            None, None, {}, [], dict(sql=sql, tier="default"), None, cache
        )["reused"]

    assert not attempt("select 1")
    assert attempt("select 1")
    assert not attempt("SELECT 1")
    evaluate.return_value = {"status": "timeout"}
    assert not attempt("select 2")
    assert not attempt("select 2")
    assert evaluate.call_count == 4


def test_no_data_or_evaluator_dependencies():
    import ast
    import inspect
    from healthbench.linking import discovery
    from healthbench import discover

    for module in (discovery, discover):
        tree = ast.parse(inspect.getsource(module))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith(
                    ("research", "datasets", "evaluation", "score")
                )
        literals = {
            x.value.casefold()
            for x in ast.walk(tree)
            if isinstance(x, ast.Constant) and isinstance(x.value, str)
        }
        assert not literals & {name.casefold() for name in study.adapter.TABLES}


def test_large_catalog_and_composite_key():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
        CREATE TABLE labels(code TEXT PRIMARY KEY, tag TEXT);
        CREATE TABLE items(code TEXT, step INTEGER, PRIMARY KEY(code,step));
        """)
        db.executemany(
            "INSERT INTO labels VALUES (?,?)",
            [(f"M{i:05}", "constant") for i in range(5000)],
        )
        db.executemany("INSERT INTO items VALUES (?,?)", [("M04999", 1), ("M04999", 2)])
        result = Discovery.inspect(db, ["items", "labels"], public=["labels"])
        assert result.index.search("M04.999") == [["labels.code", "M04999", 1.0]]
        assert result.relations["declared_primary_keys"]["items"] == ["code", "step"]
        assert result.stats["labels"][2]["code"][0] == 5000
        assert result.stats["labels"][2]["code"][3] == "A99999"
        assert result.stats["labels"][2]["tag"][2] == 1


def test_private_values_are_not_lookups():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE hidden(value TEXT); INSERT INTO hidden VALUES ('NeverDisclose');"
        )
        index = Discovery.inspect(db, ["hidden"])
        payload = index.evidence("e5", "NeverDisclose")
        assert "NeverDisclose" not in json.dumps(payload)
        assert not index.index.entries


def test_frozen_discovery():
    import csv
    from decimal import Decimal

    from research.discovery_tables import ARMS, LEVELS, STUDY, verify

    values = verify()
    assert len(values) == len(ARMS) * (len(LEVELS) + 1)
    receipts = json.loads((STUDY / "receipts.json").read_text())
    assert receipts["protocol"] == study.protocol()
    assert set(receipts["predictions"]) == set(receipts["contexts"]) == set(VARIANTS)
    assert sum(receipts["statuses"].values()) == receipts["ids"] == 2000
    with (STUDY / "usage.csv").open() as f:
        usage = list(csv.DictReader(f))
    fields = (
        "n",
        "input",
        "cached",
        "written",
        "long_write",
        "output",
        "usd",
        "edited",
        "reused",
    )
    for m, u in zip(values, usage, strict=True):
        assert (m["arm"], m["level"], m["n"]) == (u["arm"], u["level"], int(u["n"]))
        assert (
            m["executed"] + m["abstained"] + m["timeout"] + m["other_failure"] == m["n"]
        )
        assert m["accepted"] - m["gains"] + m["losses"] == next(
            r["accepted"]
            for r in values
            if r["level"] == m["level"] and r["arm"] == "d1"
        )
        assert 0 <= int(u["reused"]) <= m["executed"]
        assert 0 <= float(u["median_s"]) <= float(u["p95_s"])
        input_tokens, cached, written, long_write, output = (
            int(u[k]) for k in fields[1:6]
        )
        assert Decimal(u["usd"]) == Decimal(
            100 * (input_tokens - cached - written)
            + 10 * cached
            + 125 * (written - long_write)
            + 250 * long_write
            + 500 * output
        ).scaleb(-9)
        if m["level"] == "total":
            for k in fields:
                assert Decimal(u[k]) == sum(
                    Decimal(row[k])
                    for row in usage
                    if row["level"] in LEVELS and row["arm"] == m["arm"]
                )
