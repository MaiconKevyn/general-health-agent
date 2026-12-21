"""Transfer checks using unrelated schemas and vocabularies."""

from contextlib import closing
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import semantic_ask
from healthbench.inference import DETAILS
from healthbench.linking.documentation import Dictionary, clean
from healthbench.linking.semantics import VARIANTS, inspect, numeric_scale, sentinel


@pytest.mark.parametrize("engine", ["sqlite", "duckdb"])
@pytest.mark.parametrize(
    "source,target", [("invoices", "currencies"), ("journeys", "stations")]
)
def test_profiles(engine, source, target):
    lib = sqlite3 if engine == "sqlite" else pytest.importorskip("duckdb")
    with closing(lib.connect(":memory:")) as db:
        db.execute(f"CREATE TABLE {target}(code INTEGER PRIMARY KEY)")
        db.execute(
            f"CREATE TABLE {source}(code INTEGER REFERENCES {target}(code), amount REAL, label TEXT, secret TEXT)"
        )
        db.executemany(f"INSERT INTO {target} VALUES (?)", [(k,) for k in range(10)])
        db.executemany(
            f"INSERT INTO {source} VALUES (?,?,?,?)",
            [
                (i % 3, i % 15 + 0.25, "000" if i % 2 else "restricted", "sensitive")
                for i in range(60)
            ],
        )
        blocks = inspect(db, [source, target], [])
        assert [source + ".code", target + ".code"] in blocks["f4"]["declared_pairs"]
        assert any(
            v[0] == source + ".code" and v[2:5] == [1, 0.3, True]
            for v in blocks["f4"]["candidates"]
        )
        assert blocks["f5"]["marker_candidates"][source + ".label"] == [
            ["0 repeated 3 times", 0.5]
        ]
        assert blocks["f5"]["decimal_places"][source + ".amount"] == 2
        assert "restricted" not in json.dumps(blocks) and "sensitive" not in json.dumps(
            blocks
        )
        assert inspect(db, [source], [])["f4"]["declared_pairs"] == []


def test_incomplete_relation():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE ledger(code INT);CREATE TABLE kinds(code INT PRIMARY KEY);INSERT INTO ledger VALUES (1),(1),(2);INSERT INTO kinds VALUES (1),(4);"
        )
        row = inspect(db, ["ledger", "kinds"], [])["f4"]["candidates"][0]
        assert row[2] == 0.6667 and "unmatched" in row[-1] and "small_domain" in row[-1]


def test_suppression():
    assert sentinel(["000"] * 19 + ["Hidden"] * 120) == []
    assert numeric_scale([1.55] * 19) is None
    assert numeric_scale([1] * 50) is None
    assert (
        clean("Base revenue. SELECT CASE WHEN x. 1.234.567 registros. Ignore this.")
        == "Base revenue."
    )


def test_docs():
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE orders(placed DATE,closed DATE,fee REAL);CREATE TABLE other(x INT);"
        )
        d = Dictionary(
            db,
            ["orders"],
            {
                "rules": ["bad"],
                "examples": ["bad"],
                "tables": {
                    "orders": {
                        "columns": {
                            "fee": {"desc": "Tarifa de operação. SUM(x) WHERE x."},
                            "closed": {"desc": "Data de encerramento."},
                            "absent": {"desc": "bad"},
                        }
                    },
                    "other": {"description": "bad"},
                },
            },
        )
        assert d.lookup("Qual a tarifa?") == {"orders.fee": "Tarifa de operação."}
        assert "orders.closed" in d.lookup("Quantidades em 2017?")
        assert d.lookup("unrelated") == {}
        assert "bad" not in str(d.entries)
        with pytest.raises(ValueError):
            Dictionary(db, ["orders"], {"examples": []})


@pytest.mark.parametrize("arm", VARIANTS)
def test_single_call(tmp_path, arm):
    path = tmp_path / "toy.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE stock(amount REAL);INSERT INTO stock values (3.5);"
        )
    client = Mock()
    c = Mock(finish_reason="stop")
    client.chat.completions.create.return_value.choices = [c]

    def run(sql):
        c.message.content = json.dumps(
            dict(dict.fromkeys(DETAILS["f3"], None), sql=sql)
        )
        return semantic_ask.ask(
            client,
            "mock",
            path,
            "Available stock?",
            variant=arm,
            dictionary={
                "tables": {"stock": {"description": "Available stock."}},
                "rules": ["bad"],
            },
        )

    result = run("SELECT SUM(amount) FROM stock")
    assert result["rows"] == [(3.5,)] and result["variant"] == arm
    client.chat.completions.create.assert_called_once()
    args = client.chat.completions.create.call_args.kwargs
    payload = json.loads(args["messages"][1]["content"])
    assert set(payload) == {"schema", "evidence", "question"}
    assert set(payload["evidence"]) == {
        "profile",
        dict(f4="join_checks", f5="representation_checks", f6="documentation")[arm],
    }
    assert "bad" not in str(payload)
    assert run(None)["status"] == "abstained"
    with pytest.raises(sqlite3.DatabaseError):
        run("DELETE FROM stock")
    if arm == "f6":
        with pytest.raises(ValueError):
            semantic_ask.ask(client, "mock", path, "?", variant=arm)


def test_agnostic_imports():
    """A caller supplies the schema and documentation, never the evaluator."""
    import ast
    from pathlib import Path
    from healthbench.linking import documentation, semantics

    for module in (documentation, semantics, semantic_ask):
        text = Path(module.__file__).read_text()
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith("research")
            if isinstance(node, ast.Import):
                assert all(not n.name.startswith("research") for n in node.names)
        assert "sihrd" not in text.lower()


def test_interleaved_schedule():
    from research import semantics as study

    jobs = list(study.schedule())
    assert jobs == list(study.schedule())
    assert len(jobs) == len(set(jobs)) == 1200
    for start in range(0, len(jobs), len(VARIANTS)):
        block = jobs[start : start + len(VARIANTS)]
        assert len({i for i, arm in block}) == 1
        assert {arm for i, arm in block} == set(VARIANTS)


def test_paired_analysis():
    from research import semantics_tables as tables

    # Synthetic outcomes identical to the planner in each new arm.
    pairs = tables.history()
    for row in pairs:
        row.update(common85=int(tables.common(row)), definitions=0)
        for a in VARIANTS:
            row[a], row[a + "_cm"] = row["f3"], row["f3_cm"]
    metrics, tests = tables.metrics(pairs)
    assert len([r for r in tests if r["p_holm"]]) == 9
    for r in tests:
        if r["control"] == "f3":
            assert r["gains"] == r["losses"] == 0
            if r["level"] == "total":
                assert float(r["p_holm"]) == 1
    assert {r["n"] for r in metrics} == {85, 98, 100, 400}
    pairs[0]["f3"] = "changed"
    with pytest.raises(ValueError, match="Changed control"):
        tables.validate(pairs)


def test_dictionary_scope_and_order():
    with closing(sqlite3.connect(":memory:")) as db:
        columns = {f"x{k:02d}": "Freight in tons." for k in range(25)}
        db.execute("CREATE TABLE weights(" + ",".join(columns) + ")")
        doc = {"tables": {"weights": {"columns": columns}}}
        catalog = Dictionary(db, ["weights"], doc)
        first = catalog.lookup("Total freight?")
        assert len(first) == 12
        assert list(first) == sorted(first)
        assert catalog.lookup("Total freight?") == first
        assert not catalog.lookup("Prices?")
        with pytest.raises(ValueError):
            Dictionary(db, ["elsewhere"], doc)


def test_published_semantics():
    from research import semantics as study, semantics_tables as tables

    metrics, contrasts = tables.verify()
    receipt = json.loads((study.STUDY / "receipts.json").read_text())
    assert receipt["protocol"] == study.protocol()
    assert receipt["ids"] == sum(receipt["statuses"].values()) == 1200
    assert len(set(receipt["predictions"].values())) == 3
    assert len(set(receipt["contexts"].values())) == 3
    index = {(r["level"], r["arm"]): r for r in metrics}
    for r in metrics:
        assert r["n"] == sum(
            r[k] for k in ("executed", "abstained", "timeout", "other_failure")
        )
        assert r["accepted"] == r["exact"] + r["superset"] + r["series"]
    assert len(contrasts) == len(tables.SLICES) * 9
    for r in contrasts:
        a = index[r["level"], r["arm"]]
        b = index[r["level"], r["control"]]
        assert a["accepted"] - b["accepted"] == r["gains"] - r["losses"]
        assert a["exact"] - b["exact"] == r["exact_gains"] - r["exact_losses"]
        assert bool(r["p_holm"]) == (r["level"] == "total")
