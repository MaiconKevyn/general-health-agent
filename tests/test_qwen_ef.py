"""Offline checks for Qwen EF arms, alignment, retry and matrix generation."""

from collections import Counter
import json

import pytest

from research import qwen_ef as run
from healthbench import ollama


def cases():
    return [dict(difficulty=level) for level in run.sih.LEVELS for _ in range(100)]


def test_schedule_balanced():
    order = list(run.schedule(cases()))
    assert len(order) == len(set(order)) == 4400
    assert Counter(arm for _, arm in order) == dict.fromkeys(run.ARMS, 400)
    assert order == list(run.schedule(cases()))


@pytest.mark.parametrize("arm", run.ARMS)
def test_same_contract(arm, monkeypatch):
    sent = []

    def mock(route, payload=None):
        if route == "show":
            return dict(model_info={"model": "test"})
        assert route == "chat"
        sent.append(payload)
        fields = payload["format"]["required"]
        obj = dict.fromkeys(fields, None)
        obj["sql"] = "SELECT 1"
        return dict(
            done=True,
            model=run.pilot.MODEL,
            done_reason="stop",
            message=dict(content=json.dumps(obj)),
            prompt_eval_count=30,
            eval_count=8,
        )

    monkeypatch.setattr(ollama, "request", mock)
    result = run.predict(
        ollama.Ollama(),
        "CREATE TABLE t(x INT);",
        dict(question="Qual?", evidence={"note": "evidence"}),
        arm,
    )
    assert len(sent) == 1
    prompt = sent[0]["messages"]
    assert "DuckDB" in prompt[0]["content"] and "SQLite" not in prompt[0]["content"]
    assert set(json.loads(prompt[1]["content"])) == {"schema", "question", "evidence"}
    assert result["sql"] == "SELECT 1"
    assert result["tier"] == "local"
    assert len(sent[0]["format"]["required"]) == (
        4 if arm == "f2" else 7 if arm in ("f3", "f4", "f5", "f6") else 1
    )


def test_resume(tmp_path, monkeypatch):
    seen = []

    def mock(route, payload=None):
        if route == "version":
            return dict(version=run.VERSION)
        if route == "show":
            return dict(model_info={"model": "test"})
        seen.append(route)
        return dict(
            done=True,
            model=run.pilot.MODEL,
            done_reason="length",
            message=dict(content="{"),
            prompt_eval_count=30,
            eval_count=1536,
        )

    monkeypatch.setattr(ollama, "request", mock)
    monkeypatch.setattr(run.pilot, "check_model", lambda: None)
    sample = [dict(difficulty=level) for level in run.sih.LEVELS]
    data = {k: [dict(question="Q", evidence=None)] * 4 for k in run.ARMS}
    run.generate(tmp_path, sample, "schema", data)
    assert len(seen) == 44
    run.generate(tmp_path, sample, "schema", data)
    assert len(seen) == 44
    path = run.path_for(tmp_path, 2, "f5")
    assert run.read(path)["invalid"]
    path.write_bytes(run.path_for(tmp_path, 1, "f5").read_bytes())
    with pytest.raises(ValueError, match="Unexpected response"):
        run.generate(tmp_path, sample, "schema", data)


def test_cache_and_no_label_in_generation(monkeypatch):
    from research import qwen_ef_score as scoring

    calls = []

    def fake(db, judge, case, target, sql, invalid, series):
        assert series and not invalid
        calls.append(sql)
        return dict(status="exato", cm=1)

    monkeypatch.setattr(scoring.scorer, "evaluate", fake)
    cache = {}
    pred = dict(
        sql="SELECT 1",
        ordinal=0,
        arm="f3",
        usage=dict(prompt_eval_count=10, eval_count=12, eval_duration=1000),
        stop="stop",
        elapsed_s=1,
    )
    for k in ("f3", "e1"):
        row = scoring.assess(
            None, None, dict(difficulty="facil"), None, dict(pred, arm=k), None, cache
        )
        assert row["reused"] == (k == "e1")
    assert len(calls) == 1


def test_paired_matrix_and_family_sizes(tmp_path):
    from research import qwen_ef_tables as tbl

    d1, _ = tbl.controls()
    sample = [
        dict(
            pair=i,
            level=d1[i]["level"],
            arm=k,
            status="exato" if k == "f6" else "mismatch",
            cm=1,
            stop="stop",
            validation="skipped",
            input=10,
            output=10,
            elapsed_s=1,
            decode_s=0.4,
            reused=0,
        )
        for i in range(1, 401)
        for k in run.ARMS
    ]
    tbl.publish(tmp_path, sample)
    result = tbl.verify(tmp_path)
    assert len(result["contrasts"]) == 14
    assert len(result["matrix"]) == 60
    f6 = result["matrix"][11]
    assert f6["arm"] == "f6" and f6["qwen_ex"] == "100.00"
    assert f6["only_luna"] == 0 and f6["only_qwen"] == 71
    assert result["usage"][-1]["calls"] == 4400
    with pytest.raises(ValueError, match="distinct"):
        tbl.align(sample[1:] + sample[1:2])
    sample[0]["level"] = "bad"
    with pytest.raises(ValueError, match="Level"):
        tbl.align(sample)


def test_amendment_keeps_original_order_and_denominators():
    from research import qwen_ef_tables as tbl, qwen_ef_sample as sample

    d1, _ = tbl.controls()
    data = [dict(difficulty=d1[i]["level"]) for i in range(1, 401)]
    order = sample.prefix(data)
    assert order == list(run.schedule(data))[:550]
    ids = tbl.selected(d1, 50)
    assert [i + 1 for i, _ in order[::11]] == ids
    assert Counter(d1[i]["level"] for i in ids) == dict(
        zip(tbl.LEVELS, [13, 13, 12, 12], strict=True)
    )
    rows = [
        dict(
            pair=i + 1,
            level=data[i]["difficulty"],
            arm=k,
            status="exato" if k == "f6" else "mismatch",
            cm=0.5,
            stop="stop",
            validation="skipped",
            input=10,
            output=10,
            elapsed_s=1,
            decode_s=0.4,
            reused=0,
        )
        for i, k in order
    ]
    result = tbl.tables(rows)
    assert result["matrix"][11]["n"] == 50
    assert result["contrasts"][-1]["delta_pp"] == "100.00"
    assert result["usage"][-1]["calls"] == 550
    rows[0]["pair"] = next(i for i in d1 if i not in ids)
    with pytest.raises(ValueError, match="distinct"):
        tbl.tables(rows)


def test_sample_resumes_without_repeating_calls(tmp_path, monkeypatch):
    from research import qwen_ef_sample as sample

    items = sample.prefix(cases())
    data = {arm: [{}] * 400 for arm in run.ARMS}
    calls = []
    monkeypatch.setattr(run.ollama, "request", lambda route: {"version": run.VERSION})
    monkeypatch.setattr(run.ollama, "Ollama", lambda model: object())
    monkeypatch.setattr(run.pilot, "check_model", lambda: None)

    def respond(client, ddl, job, arm):
        calls.append(arm)
        return dict(
            model=run.pilot.MODEL,
            tier="local",
            stop="stop",
            sql="SELECT 1",
            usage=dict(prompt_eval_count=1, eval_count=1),
            elapsed_s=1,
        )

    monkeypatch.setattr(run, "predict", respond)
    sample.generate(tmp_path, items, "schema", data)
    assert calls == [arm for _, arm in items]
    assert len(calls) == 550
    old = run.read(tmp_path / "sample_responses.json")
    monkeypatch.setattr(run.ollama, "request", lambda route: pytest.fail(route))
    sample.generate(tmp_path, items, "schema", data)
    assert len(calls) == 550
    assert old == sample.snapshot(tmp_path, items)
    with pytest.raises(ValueError, match="Incomplete sample"):
        sample.snapshot(tmp_path, items[:-1])
    path = run.path_for(tmp_path, *items[0])
    path.write_bytes(run.path_for(tmp_path, *items[-1]).read_bytes())
    with pytest.raises(ValueError, match="Unexpected response"):
        sample.snapshot(tmp_path, items)
