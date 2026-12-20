"""Local controls for the full SIHRD9 paired comparison."""

from collections import Counter

import pytest

from healthbench.run import save
from research import qwen400 as run
from research import qwen400_tables as tables


def cases():
    return [
        dict(difficulty=k, question=str(i)) for k in tables.LEVELS for i in range(100)
    ]


def test_schedule():
    data = cases()
    sequence = run.schedule(data)
    assert sorted(sequence) == list(range(400))
    assert [data[i]["difficulty"] for i in sequence] == list(tables.LEVELS) * 100
    for k in range(4):
        assert Counter(run.order(i)[0] for i in range(k, 400, 4)) == {
            "zero": 50,
            "c3": 50,
        }


def test_local_pair_and_resume(tmp_path, monkeypatch):
    data = cases()
    jobs = [dict(question=c["question"], evidence={}) for c in data]
    save(tmp_path / "jobs.json", dict(ddl="CREATE TABLE rows(x TEXT);", jobs=jobs))
    seen = []

    class MockClient:
        def __init__(self, model):
            self.model = model

        def complete(self, messages, schema):
            seen.append(bool(schema))
            return dict(
                model=self.model,
                usage={"eval_count": 5},
                elapsed_s=1,
                finish_reason="stop",
                text='{"sql":"SELECT 1"}' if schema else "SELECT 1",
            )

    monkeypatch.setattr(run.pilot, "check_model", lambda: None)
    monkeypatch.setattr(run.ollama, "Ollama", MockClient)
    monkeypatch.setattr(run.ollama, "request", lambda route: dict(version="0.40.24"))
    run.generate(tmp_path, {}, data)
    assert seen[:10] == [False, True] * 4 + [True, False]
    assert len(seen) == 800
    path = tmp_path / "predictions/350-zero.json"
    path.unlink()
    with pytest.raises(ValueError, match="Incomplete"):
        run.inventory(tmp_path, {}, data)
    run.generate(tmp_path, {}, data)
    assert len(seen) == 801 and not seen[-1]
    assert len(run.inventory(tmp_path, {}, data)) == 800
    other = tmp_path / "predictions/351-zero.json"
    path.write_bytes(other.read_bytes())
    with pytest.raises(ValueError, match="Misaligned"):
        run.inventory(tmp_path, {}, data)


def test_scoring_and_reconstruction(tmp_path, monkeypatch):
    calls = []

    def evaluate(db, judge, case, target, sql, invalid, series):
        assert series and not invalid
        calls.append(sql)
        return dict(status="exato" if sql == "SELECT 1" else "mismatch", cm=0.5)

    monkeypatch.setattr(run.scoring, "evaluate", evaluate)
    usage = dict(prompt_eval_count=2, eval_count=5, eval_duration=250000000)
    folder = tmp_path / "scores"
    folder.mkdir()
    for i, case in enumerate(cases()):
        records = {
            (i, k): dict(
                sql="SELECT 1" if i % 4 == 0 or i % 4 == j + 1 else "SELECT 2",
                invalid=False,
                usage=usage,
                elapsed_s=1,
                finish_reason="stop",
            )
            for j, k in enumerate(run.ARMS)
        }
        rows = run.assess(None, None, case, None, records, None, i)
        save(folder / f"{i}.json", rows)
    assert len(calls) == 600
    tables.publish(tmp_path)
    summary = tables.verify(tmp_path)
    assert summary[2]["accepted"] == 200
    assert summary[2]["both"] == summary[2]["neither"] == 100
    assert summary[2]["only_agent"] == summary[2]["only_zero"] == 100
    assert summary[2]["p_exact"] == "1"
    assert summary[2]["changed"] == 0
    assert summary[2]["gains_vs_c3"] == summary[2]["losses_vs_c3"] == 0
    assert (
        (tmp_path / "performance.csv")
        .read_text()
        .splitlines()[-1]
        .startswith("total,800,")
    )
    rows[-1]["elapsed_s"] = 1
    save(folder / "399.json", rows)
    with pytest.raises(ValueError, match="duplicate inference"):
        tables.publish(tmp_path)


def test_published_comparison():
    zero, c3, d1 = tables.verify()[:3]
    assert zero["accepted"] == 145
    assert c3["accepted"] == d1["accepted"] == 151
    assert d1["changed"] == 0
    assert (d1["both"], d1["only_agent"], d1["only_zero"], d1["neither"]) == (
        123,
        28,
        22,
        227,
    )
    assert d1["exact"] - zero["exact"] == 2
    assert d1["executed"] - zero["executed"] == -6
    assert float(d1["p_exact"]) == pytest.approx(0.479887662)
