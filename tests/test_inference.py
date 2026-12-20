"""Synthetic transfer, privacy boundaries and one-call contracts for F.1–F.3."""

import ast
from contextlib import closing
import inspect
import json
import sqlite3
from unittest.mock import Mock

import pytest

from healthbench import infer, inference
from healthbench.linking import contrasts
from research import inference as experiment


@pytest.mark.parametrize("engine", ["sqlite", "duckdb"])
@pytest.mark.parametrize("table", ["orders", "journeys"])
def test_profile_unfamiliar_tables(engine, table):
    lib = sqlite3 if engine == "sqlite" else pytest.importorskip("duckdb")
    with closing(lib.connect(":memory:")) as db:
        db.execute(
            f"CREATE TABLE {table}(k INTEGER PRIMARY KEY, mass_unit INT, mass REAL, start_at DATE, finish_at DATE, password INT, label TEXT)"
        )
        db.executemany(
            f"INSERT INTO {table} VALUES (?,?,?,?,?,?,?)",
            [
                (
                    i,
                    0 if i < 40 else 1,
                    (i % 3) + 10 * (i >= 40),
                    "2010-12-31",
                    "2011-01-01" if i < 40 else "2010-12-31",
                    i,
                    "Restricted",
                )
                for i in range(80)
            ],
        )
        db.execute("CREATE TABLE unrelated(credit INT, credit_rate INT)")
        blocks = contrasts.contrasts(db, [table])
        with pytest.raises(ValueError if engine == "sqlite" else lib.CatalogException):
            contrasts.contrasts(db, ["missing"])
    text = json.dumps(blocks, allow_nan=False)
    assert not any(
        s in text for s in ("password", "Restricted", "unrelated", "2010-12-31")
    )
    assert [table, "start_at", "finish_at", "calendar", 0.5, 0.5, 0.5] in blocks["f2"][
        "contrasts"
    ]
    assert any(row[3] == "positive" for row in blocks["f2"]["contrasts"])
    first = blocks["f1"]["conditional_profiles"][0]
    assert first[:3] == [table, "mass_unit", "mass"] and first[3] > 0.9
    assert [row[0] for row in first[4]] == [0.5, 0.5]


def test_strict_group_minimum_and_nonfinite():
    assert contrasts.profile([0] * 20 + [1] * 19, list(range(39))) is None
    assert contrasts.profile([0] * 20 + [1] * 20, [2] * 40) is None
    assert (
        contrasts.profile([0] * 20 + [1] * 20, [2] * 20 + [None, float("inf")] * 10)
        is None
    )
    assert contrasts.profile([0] * 20 + [1] * 20, [1] * 20 + [9] * 20)[0] == 1


def mock_call(variant, sql):
    obj = dict.fromkeys(inference.DETAILS[variant], "sample")
    obj["sql"] = sql
    client = Mock()
    choice = Mock(finish_reason="stop")
    client.chat.completions.create.return_value.choices = [choice]
    choice.message.content = json.dumps(obj)
    return client


@pytest.mark.parametrize("arm", inference.VARIANTS)
def test_ask_only_one_call(arm, tmp_path):
    path = tmp_path / "unfamiliar.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE tickets(code TEXT); INSERT INTO tickets VALUES ('PrivateWord');"
        )
    client = mock_call(arm, "SELECT count(*) FROM tickets")
    result = infer.ask(client, "mock", path, "How many tickets?", variant=arm)
    assert result["rows"] == [(1,)]
    assert set(result["details"]) == set(inference.DETAILS[arm])
    client.chat.completions.create.assert_called_once()
    args = client.chat.completions.create.call_args.kwargs
    assert args["store"] is False
    payload = json.loads(args["messages"][1]["content"])
    assert set(payload) == {"question", "schema", "evidence"}
    assert "PrivateWord" not in str(payload)
    assert "profile" in payload["evidence"]
    assert ("contrasts" in payload["evidence"]) == (arm == "f2")
    assert ("conditional_profiles" in payload["evidence"]) == (arm == "f1")
    assert (
        list(args["response_format"]["json_schema"]["schema"]["properties"])[-1]
        == "sql"
    )
    no = infer.ask(mock_call(arm, None), "mock", path, "?", variant=arm)
    assert no["status"] == "abstained" and not no["rows"]
    with pytest.raises(sqlite3.DatabaseError):
        infer.ask(mock_call(arm, "DELETE FROM tickets"), "mock", path, "?", variant=arm)


def test_dialect_and_structure():
    client = mock_call("f1", "SELECT 1")
    r = inference.predict(
        client, "mock", "schema", "question", {}, variant="f3", dialect="DuckDB"
    )
    assert r["invalid"]
    sent = client.chat.completions.create.call_args.kwargs
    assert "DuckDB" in sent["messages"][0]["content"]
    assert "SQLite" not in sent["messages"][0]["content"]
    with pytest.raises(ValueError):
        inference.predict(
            client, "mock", "schema", "question", {}, variant="f1", dialect="Other"
        )


def test_general_modules_and_schedule():
    pairs = list(experiment.schedule())
    assert len(pairs) == len(set(pairs)) == 1200
    assert pairs == list(experiment.schedule())
    assert all(len({i for i, a in pairs[j : j + 3]}) == 1 for j in range(0, 1200, 3))
    for module in (inference, contrasts, infer):
        for node in ast.walk(ast.parse(inspect.getsource(module))):
            if isinstance(node, ast.ImportFrom):
                assert not (node.module or "").startswith(
                    ("research", "datasets", "score")
                )
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert node.value.lower() not in experiment.adapter.TABLES


def test_dual_control_and_subgroup():
    from research import inference_tables as t

    pairs = []
    for r in t.history():
        row = dict(
            r, common98=int(t.common(r)), alternative=0, clarification=0, planned=1
        )
        for a in t.NEW:
            row[a] = r["e1"]
            row[a + "_cm"] = r["e1_cm"]
        pairs.append(row)
    metrics, tests = t.metrics(pairs)
    total = [r for r in tests if r["level"] == "total"]
    assert len(total) == 6
    assert {r["p_holm"] for r in tests if r["level"] != "total"} == {""}
    assert all(float(r["p_holm"]) >= float(r["p"]) for r in total)
    assert all(r["accepted"] == 0 for r in metrics if r["level"] == "common98")
    for cell in total:
        if cell["control"] == "e1":
            assert cell["gains"] == cell["losses"] == 0
        else:
            assert (cell["gains"], cell["losses"]) == (32, 17)
    pairs[0]["d1"] = "bad"
    with pytest.raises(ValueError, match="control"):
        t.metrics(pairs)
    with pytest.raises(ValueError):
        t.metrics(pairs[1:])


def test_frozen_f_study():
    from research import inference_tables as t
    from healthbench.prepare import digest

    result, comparisons = t.verify()
    rows = t.rows(t.STUDY / "paired.csv")
    receipt = json.loads((t.STUDY / "receipts.json").read_text())
    assert receipt["ids"] == sum(receipt["statuses"].values()) == 1200
    assert receipt["protocol"] == experiment.protocol()
    assert receipt["scoring"]["script"] == digest(
        experiment.ROOT / "research/inference_score.py"
    )
    assert set(receipt["contexts"]) == set(receipt["predictions"]) == set(t.NEW)
    assert (
        receipt["contexts"]["f3"]
        == json.loads((t.prior.STUDY / "receipts.json").read_text())["contexts"]["e1"]
    )
    assert sum(int(p["common98"]) for p in rows) == 98
    for r in result:
        assert (
            r["n"] == r["executed"] + r["other_failure"] + r["abstained"] + r["timeout"]
        )
        assert r["accepted"] == r["exact"] + r["superset"] + r["series"]
    index = {(r["level"], r["arm"]): r for r in result}
    for p in comparisons:
        for metric, prefix in [("accepted", ""), ("exact", "exact_")]:
            delta = (
                index[p["level"], p["arm"]][metric]
                - index[p["level"], p["control"]][metric]
            )
            assert delta == p[prefix + "gains"] - p[prefix + "losses"]
