import csv
import json
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest

from healthbench import agent, planning
from healthbench.ask import ask
from healthbench.datasets import Case, load
from healthbench.prepare import SPIDER
from healthbench.report import report
from healthbench.run import generate, read, save, validate
from healthbench.score import evaluate_all

PLAN = dict(
    intent="aggregate",
    entity="items",
    row_grain="single total",
    aggregation="count",
    filters=["color = 'Red'"],
    group_by=[],
    ranking=None,
    output_columns=["n"],
)
SQL = "SELECT COUNT(*) AS n FROM items WHERE color='Red'"


def client_for(payload, finish="stop"):
    client = Mock()
    reply = client.chat.completions.create.return_value
    choice = Mock(finish_reason=finish)
    choice.message.content = json.dumps(payload)
    reply.choices = [choice]
    reply.model = "model"
    reply.usage = None
    reply.id = "test"
    reply.service_tier = "default"
    return client


@pytest.fixture
def db(tmp_path):
    path = tmp_path / "example.sqlite"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(
            "CREATE TABLE items(color TEXT); INSERT INTO items VALUES('Red'),('Blue');"
        )
    return path


def test_one_call_same_input_as_b(db):
    client = client_for(dict(plan=PLAN, sql=SQL))
    result = ask(client, "model", db, "Count red items", variant="b2")
    assert result == dict(plan=PLAN, sql=SQL, status="executed", rows=[(1,)])
    call = client.chat.completions.create
    call.assert_called_once()
    kwargs = call.call_args.kwargs
    assert kwargs["store"] is False
    schema = kwargs["response_format"]["json_schema"]
    assert schema["strict"] and schema["schema"]["required"] == ["plan", "sql"]
    b = client_for(dict(sql=SQL))
    ask(b, "model", db, "Count red items", variant="b")
    original = b.chat.completions.create.call_args.kwargs
    assert kwargs["messages"][1] == original["messages"][1]
    assert "Red" in kwargs["messages"][1]["content"]
    assert original["response_format"] == agent.FORMAT
    assert original["messages"][0]["content"] == agent.SYSTEM


@pytest.mark.parametrize(
    "plan,sql,finish",
    [
        (None, SQL, "stop"),
        (PLAN, None, "stop"),
        (PLAN, "", "stop"),
        (dict(PLAN, output_columns=[]), SQL, "stop"),
        (dict(PLAN, extra=True), SQL, "stop"),
        (dict(PLAN, entity=3), SQL, "stop"),
        (PLAN, SQL, "length"),
    ],
)
def test_inconsistent_plan_is_invalid(plan, sql, finish):
    client = client_for(dict(plan=plan, sql=sql), finish)
    result = planning.predict(client, "model", "ddl", "q")
    assert result["invalid"] and "sql" not in result
    client.chat.completions.create.assert_called_once()


def test_abstention(db):
    client = client_for(dict(plan=None, sql=None))
    assert ask(client, "model", db, "q", variant="b2") == dict(
        status="abstained", plan=None, sql=None
    )


def test_checkpoint_and_no_leakage(tmp_path, db, monkeypatch):
    for f in ("dataset", "audit"):
        save(tmp_path / f"{f}.json", {})
    items = [
        Case("bird", "0", db, "Count red items", "SECRET_GOLD", evidence="SECRET_HINT")
    ]
    client = client_for(dict(sql=SQL, plan=PLAN))
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kw: closing(client))

    def run(variant="b2"):
        generate(tmp_path, items, "model", "fake", 1, False, variant)

    run()
    run()
    client.chat.completions.create.assert_called_once()
    assert "SECRET" not in repr(client.chat.completions.create.call_args)
    file = tmp_path / "predictions/bird-0.json"
    rec = read(file)
    assert rec["plan"] == PLAN and rec["sql"] == SQL and rec["linked_columns"] == 1
    with pytest.raises(ValueError, match="differs"):
        run("b")
    del rec["plan"]
    save(file, rec)
    with pytest.raises(ValueError):
        run()


@pytest.mark.integration
@pytest.mark.skipif(not SPIDER.exists(), reason="requires Spider")
def test_four_way_report(tmp_path, monkeypatch):
    cases = load("spider")[:2]
    a, b, b1, b2 = folders = [tmp_path / v for v in ("a", "b", "b1", "b2")]
    for folder in folders:
        folder.mkdir()
        validate(folder, cases)
        variant = folder.name

        def prediction(client, model, ddl, question, clock, hint, v=variant):
            i = int(question == cases[1].question)
            sql = cases[i].gold if v == "b2" or (v == "a") == bool(i) else "SELECT -999"
            plan = (
                {"plan": dict(PLAN, entity="</script><script>blocked()")}
                if v == "b2"
                else {}
            )
            return dict(
                sql=sql, elapsed_s=1, usage={}, model="mock", tier="test", **plan
            )

        monkeypatch.setattr("healthbench.run.OpenAI", lambda **kw: closing(Mock()))
        monkeypatch.setattr("healthbench.run.predict", prediction)
        monkeypatch.setattr("healthbench.planning.predict", prediction)
        monkeypatch.setattr("healthbench.output.predict", prediction)
        generate(folder, cases, "mock", "fake", 1, False, variant)
        evaluate_all(folder, 1)
    report(b1, [a, b, b2])
    comparisons = read(b1 / "comparison.json")["comparisons"]
    assert set(comparisons) == {"a", "b", "b2"}
    assert comparisons["b2"]["spider"]["answerable"]["lost"] == 1
    assert "</script><script>blocked()" not in (b1 / "report.html").read_text()
    report(b2, [a, b, b1])
    with (b2 / "comparison.csv").open() as handle:
        pairs = list(csv.DictReader(handle))
    assert [r["change_vs_a"] for r in pairs] == ["gained", "same"]
    assert [r["change_vs_b"] for r in pairs] == ["same", "gained"]
    assert (
        read(b2 / "comparison.json")["comparisons"]["b"]["spider"]["all"]["gained"] == 1
    )
    assert "</script><script>blocked()" not in (b2 / "report.html").read_text()
    with pytest.raises(ValueError, match="Repeated"):
        report(b2, [a, a])
    scores = read(b / "summary.json")
    scores["protocol"]["linking"] = {}
    save(b / "summary.json", scores)
    with pytest.raises(ValueError, match="linking"):
        report(b2, [a, b])


def test_b1_matches_b2_instructions(db):
    from healthbench import output

    shared = planning.INSTRUCTIONS.split("set both plan and sql to null.")[1]
    shared = shared.removesuffix(" Ensure the final SELECT matches the plan.")
    assert output.INSTRUCTIONS == shared.replace(
        "In output_columns", "In the final SELECT"
    )
    calls = {}
    for v in ("b", "b1", "b2"):
        client = client_for({"sql": SQL, **({"plan": PLAN} if v == "b2" else {})})
        result = ask(client, "model", db, "Count red items", "2024", variant=v)
        assert result["rows"] == [(1,)]
        assert ("plan" in result) == (v == "b2")
        call = client.chat.completions.create
        call.assert_called_once()
        calls[v] = call.call_args.kwargs
    assert (
        calls["b1"]["messages"][1]
        == calls["b"]["messages"][1]
        == calls["b2"]["messages"][1]
    )
    assert calls["b1"]["messages"][0]["content"] == agent.SYSTEM + output.INSTRUCTIONS
    assert (
        calls["b1"]["response_format"] == calls["b"]["response_format"] == agent.FORMAT
    )
    assert not calls["b1"]["store"]


def test_b1_run(tmp_path, db, monkeypatch):
    for f in ("dataset", "audit"):
        save(tmp_path / f"{f}.json", {})
    items = [Case("bird", "0", db, "Count red items", "SECRET", evidence="SECRET")]
    client = client_for({"sql": None})
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kw: closing(client))
    for _ in range(2):
        generate(tmp_path, items, "model", "fake", 1, False, "b1")
    client.chat.completions.create.assert_called_once()
    assert "SECRET" not in repr(client.chat.completions.create.call_args)
    assert read(tmp_path / "config.json")["output"]
    p = tmp_path / "predictions/bird-0.json"
    record = read(p)
    assert (
        record["sql"] is None and record["linked_columns"] == 1 and "plan" not in record
    )
    save(p, dict(record, plan=None))
    with pytest.raises(ValueError):
        generate(tmp_path, items, "model", "fake", 1, False, "b1")


@pytest.mark.parametrize(
    "payload", [{"plan": None, "sql": None}, {"sql": " "}, {"sql": 123}, {}]
)
def test_b1_rejects_invalid(payload):
    from healthbench import output

    assert output.predict(client_for(payload), "model", "ddl", "q")["invalid"]


@pytest.mark.parametrize(
    "sql", [SQL, "SELECT color,COUNT(*) FROM items GROUP BY color", None]
)
def test_projection_changes_only_instructions(db, sql):
    from healthbench import projection

    calls = {}
    for variant in ("b1", "c1"):
        client = client_for({"sql": sql})
        answer = ask(
            client,
            "model",
            db,
            "For each color show its name and count",
            "2024",
            variant=variant,
        )
        assert answer["sql"] == sql and "plan" not in answer
        if sql and "GROUP BY" in sql:
            assert answer["rows"] == [("Blue", 1), ("Red", 1)]
        call = client.chat.completions.create
        call.assert_called_once()
        calls[variant] = call.call_args.kwargs
    calls["b1"]["messages"][0]["content"] += projection.PROJECTION
    assert calls["c1"] == calls["b1"]


def test_projection_run_resume(tmp_path, db, monkeypatch):
    for f in ("dataset", "audit"):
        save(tmp_path / f"{f}.json", {})
    items = [Case("bird", "0", db, "Count red items", "SECRET", evidence="SECRET")]
    client = client_for({"sql": None})
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kw: closing(client))
    for _ in range(2):
        generate(tmp_path, items, "model", "fake", 1, False, "c1")
    client.chat.completions.create.assert_called_once()
    assert "SECRET" not in repr(client.chat.completions.create.call_args)
    assert read(tmp_path / "config.json")["projection"]
    p = tmp_path / "predictions/bird-0.json"
    record = read(p)
    assert record["linked_columns"] == 1 and record["sql"] is None
    save(p, dict(record, plan=None))
    with pytest.raises(ValueError, match="C.1 checkpoint"):
        generate(tmp_path, items, "model", "fake", 1, False, "c1")


@pytest.mark.parametrize(
    "sql",
    [
        "WITH t AS (SELECT color,DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS r FROM items GROUP BY color) SELECT color FROM t WHERE r<=1 ORDER BY color",
        "SELECT color FROM items GROUP BY color ORDER BY COUNT(*) DESC,color LIMIT 1",
        None,
    ],
)
def test_ranking_isolated_from_projection(db, sql):
    from healthbench import ranking, projection

    calls = {}
    for v in ("b1", "c2", "c3"):
        client = client_for({"sql": sql})
        question = (
            "Top color by frequency, including ties"
            if sql and "DENSE_RANK" in sql
            else "Exactly one most frequent color, alphabetical tie-break"
        )
        result = ask(client, "model", db, question, "2024", variant=v)
        assert result["sql"] == sql and "plan" not in result
        if sql:
            assert result["rows"] == (
                [("Blue",), ("Red",)] if "DENSE_RANK" in sql else [("Blue",)]
            )
        call = client.chat.completions.create
        call.assert_called_once()
        calls[v] = call.call_args.kwargs
    base = calls["b1"]["messages"][0]["content"]
    calls["b1"]["messages"][0]["content"] = (
        base + projection.PROJECTION + ranking.RANKING
    )
    assert calls["c3"] == calls["b1"]
    calls["b1"]["messages"][0]["content"] = base + ranking.RANKING
    assert calls["c2"] == calls["b1"]
    assert projection.PROJECTION not in calls["c2"]["messages"][0]["content"]


@pytest.mark.parametrize("variant", ["c2", "c3"])
def test_ranking_run_resume(tmp_path, db, monkeypatch, variant):
    for f in ("dataset", "audit"):
        save(tmp_path / f"{f}.json", {})
    cases = [Case("bird", "0", db, "Count red items", "SECRET", evidence="SECRET")]
    client = client_for({"sql": None})
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kw: closing(client))
    for _ in range(2):
        generate(tmp_path, cases, "model", "fake", 1, False, variant)
    call = client.chat.completions.create
    call.assert_called_once()
    assert "SECRET" not in repr(call.call_args)
    cfg = read(tmp_path / "config.json")
    assert cfg["output"] and cfg["ranking"] and cfg["sql_only"]
    assert ("projection" in cfg) == (variant == "c3")
    if variant == "c3":
        assert cfg["combined"] and cfg["instructions_sha256"]
    p = tmp_path / "predictions/bird-0.json"
    pred = read(p)
    assert pred["linked_columns"] == 1 and pred["sql"] is None
    save(p, dict(pred, plan=None))
    with pytest.raises(ValueError, match=f"C.{variant[1]} checkpoint"):
        generate(tmp_path, cases, "model", "fake", 1, False, variant)


def test_combined_keeps_requested_scores_and_ties(db):
    sql = (
        "WITH scores AS (SELECT color, COUNT(*) AS n, "
        "DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS position "
        "FROM items GROUP BY color) "
        "SELECT color, n FROM scores WHERE position=1 ORDER BY color"
    )
    client = client_for({"sql": sql})
    result = ask(
        client,
        "model",
        db,
        "Most frequent colors with their counts, including ties",
        variant="c3",
    )
    client.chat.completions.create.assert_called_once()
    assert result["sql"] == sql and result["rows"] == [("Blue", 1), ("Red", 1)]


def test_combined_rejects_extra_plan_without_retry(db):
    client = client_for({"sql": SQL, "plan": PLAN})
    with pytest.raises(ValueError, match="Invalid model output"):
        ask(client, "model", db, "Count red items", variant="c3")
    client.chat.completions.create.assert_called_once()
