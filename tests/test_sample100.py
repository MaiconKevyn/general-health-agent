"""Fixed cohorts, simulated local calls and separate scoring of abstentions."""

from collections import Counter
import json
import sqlite3

import pytest

from healthbench import ollama
from research import sample100, sample_sets, sample_local as local
from research import qwen_ef_sample as ef, qwen_ef_tables as tbl


def labels(dataset):
    return [
        k
        for k, n in zip(
            sample100.QUOTAS[dataset], sample100.SIZES[dataset], strict=True
        )
        for _ in range(n)
    ]


@pytest.mark.parametrize("dataset", sample100.QUOTAS)
def test_draw(dataset):
    groups = labels(dataset)
    draw = sample100.positions(dataset, groups)
    assert draw == sample100.positions(dataset, groups)
    assert len(set(draw)) == len(draw) == 100
    assert Counter(groups[i] for i in draw) == sample100.QUOTAS[dataset]
    with pytest.raises(ValueError, match="Unexpected strata"):
        sample100.positions(dataset, groups[:-1])


def test_preserves_generation_and_historical_controls():
    d1, _ = tbl.controls()
    rows = [dict(difficulty=d1[k]["level"]) for k in sorted(d1)]
    jobs = ef.schedule(rows, 100)
    first = ef.prefix(rows)
    assert len(jobs) == len(set(jobs)) == 1100
    assert first == jobs[:550]
    assert not ({i for i, _ in first} & {i for i, _ in jobs[550:]})
    order = [i for i, _ in jobs[::11]]
    assert [i + 1 for i in order] == tbl.selected(d1, 100)
    receipt = json.loads((sample_sets.STUDY / "samples.json").read_text())
    assert sample_sets.stamp(order) == receipt["sihrd9"]["sample_sha256"]
    assert Counter(rows[i]["difficulty"] for i in order) == sample100.QUOTAS["sihrd9"]


def test_selection_is_not_driven_by_answers(monkeypatch):
    groups = labels("sihrd9")
    rows = [dict(id=str(i), question="q", gold_sql="SELECT 1") for i in range(400)]
    _, positions, original = sample_sets.select("sihrd9", rows, groups)
    rows[0]["gold_sql"] = "SELECT 2"
    _, again, modified = sample_sets.select("sihrd9", rows, groups)
    assert positions == again and original != modified
    monkeypatch.setattr(sample_sets, "population", lambda *args: (rows, groups))
    with pytest.raises(ValueError, match="Changed sample"):
        sample_sets.load("sihrd9")


@pytest.mark.parametrize("arm", local.ARMS)
def test_local_variants_on_other_schema(arm, tmp_path, monkeypatch):
    db = tmp_path / "music.sqlite"
    with sqlite3.connect(db) as conn:
        conn.executescript(
            "CREATE TABLE album(title TEXT,year INT); INSERT INTO album VALUES('ABC',2020);"
        )
    conn.close()
    requests = []

    def mock(route, payload=None):
        if route == "show":
            return dict(model_info={"model": "test"})
        assert route == "chat"
        requests.append(payload)
        response = dict.fromkeys(payload["format"]["required"], None)
        response["sql"] = "SELECT count(*) FROM album"
        return dict(
            done=True,
            model="local",
            done_reason="stop",
            message=dict(content=json.dumps(response)),
            prompt_eval_count=80,
            eval_count=9,
        )

    monkeypatch.setattr(ollama, "request", mock)
    q = "Quantos álbuns?"
    linked = local.context(db, arm)(q)
    result = local.generate(
        ollama.Ollama("local"), arm, local.database.schema(db), q, None, linked
    )
    assert result["sql"] == "SELECT count(*) FROM album"
    assert len(requests) == 1
    keys = json.loads(requests[0]["messages"][1]["content"])
    assert set(keys) <= {"schema", "question", "evidence"}
    assert keys["question"] == q


def test_denominators():
    groups = [
        (True, "correct_sql"),
        (True, "invalid"),
        (True, "missed"),
        (False, "correct_abstention"),
        (False, "sql_error"),
        (False, "invalid"),
    ]
    rows = [
        dict(answerable=a, status=s, cm=float(s == "correct_sql") if a else None)
        for a, s in groups
    ]
    metrics = local.summarize(rows)
    assert metrics["ex_pct"] == metrics["cm_pct"] == 100 / 3
    assert metrics["attempts"] == metrics["correct_abstentions"] == 1
    assert metrics["invalid"] == 2


def test_local_checkpoint_and_score(tmp_path, monkeypatch):
    from healthbench.datasets import Case

    db = tmp_path / "other.sqlite"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE items(code TEXT)")
    conn.close()
    cases = [Case("bird", "0", db, "Question", "SELECT 1")]
    calls = []

    def mock(route, payload=None):
        if route == "tags":
            return dict(models=[dict(name="demo", digest="123")])
        if route == "version":
            return dict(version="demo")
        if route == "show":
            return dict(model_info={"model": "test"})
        calls.append(route)
        return dict(
            done=True,
            model="demo",
            done_reason="stop",
            message=dict(content='{"sql":"SELECT 1"}'),
            prompt_eval_count=18,
            eval_count=7,
        )

    monkeypatch.setattr(ollama, "request", mock)
    for _ in range(2):
        local.collect(tmp_path, cases, "d1", "demo")
    assert calls == ["chat"]
    monkeypatch.setattr(local.score, "query", lambda case, sql: [(1,)])
    monkeypatch.setattr(local.score, "equal", lambda *args: True)
    monkeypatch.setattr(local, "component_match", lambda gold, sql: 1)
    local.measure(tmp_path, cases, [{}], "demo")
    assert local.run.read(tmp_path / "summary.json")["ex_pct"] == 100
    (tmp_path / "prediction-0.json").write_text("{}")
    with pytest.raises(ValueError, match="Changed response"):
        local.measure(tmp_path, cases, [{}], "demo")
