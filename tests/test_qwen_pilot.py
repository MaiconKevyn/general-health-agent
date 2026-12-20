"""Use temporary databases and simulated Ollama responses, without a running model."""

import csv
import json
import sqlite3
from collections import Counter

import pytest

from healthbench import agent, combined, d1, ollama
from research import qwen_pilot as pilot
from research import qwen_score, qwen_tables


def test_local_transport_uses_existing_d1(tmp_path, monkeypatch):
    db = tmp_path / "sample.sqlite"
    with sqlite3.connect(db) as con:
        con.executescript(
            "CREATE TABLE items(kind TEXT); INSERT INTO items VALUES ('BLUE');"
        )
    sent = []
    sql = "SELECT COUNT(*) FROM items WHERE kind='blue'"

    def mock(route, payload):
        if route == "show":
            return {"model_info": {"general.architecture": "qwen2"}}
        assert route == "chat"
        sent.append(payload)
        return dict(
            model=pilot.MODEL,
            done=True,
            done_reason="stop",
            message={"content": json.dumps({"sql": sql})},
            eval_count=12,
        )

    monkeypatch.setattr(ollama, "request", mock)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    result = d1.ask(ollama.Ollama(), pilot.MODEL, db, "How many blue items?")
    assert len(sent) == 1 and sent[0]["stream"] is False
    assert sent[0]["format"] == agent.FORMAT["json_schema"]["schema"]
    assert sent[0]["options"]["temperature"] == 0
    assert sent[0]["options"]["num_ctx"] == 8192
    assert result["raw_sql"] == sql and "'BLUE'" in result["sql"]
    assert result["rows"] == [(1,)]


def test_reject_remote_and_unpinned(monkeypatch):
    monkeypatch.setattr(
        ollama,
        "request",
        lambda *args: dict(model_info={"arch": "x"}, remote_host="remote"),
    )
    with pytest.raises(ValueError, match="local model"):
        ollama.Ollama()
    monkeypatch.setattr(
        ollama,
        "request",
        lambda *args: dict(models=[dict(name=pilot.MODEL, digest="other")]),
    )
    with pytest.raises(ValueError, match="pinned"):
        pilot.check_model()


def test_only_c3_sees_candidates():
    ddl = "CREATE TABLE t(x TEXT);"
    q = "Que cor?"
    evidence = {"candidate_database_values": ["XYZ"]}
    for arm in pilot.ARMS:
        system, user = pilot.prompt(arm, ddl, q, evidence)
        assert "DuckDB" in system["content"]
        assert "SQLite" not in system["content"]
        assert ("XYZ" in user["content"]) == (arm == "c3")
        if arm in ("a", "c3"):
            message = agent.messages(ddl, q, evidence=evidence if arm == "c3" else None)
            expected = agent.SYSTEM + (combined.INSTRUCTIONS if arm == "c3" else "")
            assert system["content"] == expected.replace("SQLite", "DuckDB")
            assert user == message[1]
        else:
            assert system["content"].endswith(ddl) and user["content"] == q


@pytest.mark.parametrize(
    ("arm", "text", "reason", "sql", "invalid"),
    [
        ("zero", "```sql\nSELECT 1;\n```", "stop", "SELECT 1;", False),
        ("zero", "SELECT 1", "length", None, True),
        ("json", '{"sql":null}', "stop", None, False),
        ("json", '{"sql":"SELECT 1"}', "stop", "SELECT 1", False),
        ("c3", '{"sql":"SELECT 1","other":true}', "stop", None, True),
        ("a", "select 1", "stop", None, True),
        ("c3", '{"sql":"   "}', "stop", None, True),
    ],
)
def test_decode(arm, text, reason, sql, invalid):
    row = pilot.decode(arm, dict(text=text, finish_reason=reason))
    assert row["sql"] == sql and row["invalid"] is invalid


def test_balanced_schedule():
    cases = [dict(difficulty=level) for level in pilot.sih.LEVELS for _ in range(100)]
    indices = pilot.sample(cases)
    assert len(set(indices)) == 20
    assert [cases[i]["difficulty"] for i in indices] == list(pilot.sih.LEVELS) * 5
    assert pilot.sample(cases) == indices
    for k in range(4):
        assert Counter(pilot.order(i)[k] for i in range(20)) == dict.fromkeys(
            pilot.ARMS, 5
        )


def test_reuse_same_sql_and_account_for_abstention(tmp_path, monkeypatch):
    def judge(db, fn, case, target, sql, invalid, series):
        assert series and not invalid
        executed.append(sql)
        return dict(status="exato" if sql else "abstained", cm=1 if sql else 0)

    monkeypatch.setattr(qwen_score.scoring, "evaluate", judge)
    executed = []
    usage = dict(prompt_eval_count=10, eval_count=10, eval_duration=1000000000)
    records = {
        (i, arm): dict(
            sql=None if arm == "zero" else "SELECT 1",
            invalid=False,
            usage=usage,
            elapsed_s=2,
        )
        for i in range(20)
        for arm in pilot.ARMS
    }
    rows = []
    for i in range(20):
        case = dict(difficulty=pilot.sih.LEVELS[i % 4])
        rows.extend(
            qwen_score.assess(None, None, case, None, records, tmp_path / "mirror", i)
        )
    assert len(executed) == 40
    total = qwen_tables.summarize(rows)
    assert total[0]["abstained"] == 20 and total[4]["gains_vs_zero"] == 20
    assert qwen_tables.performance(rows)[-1]["calls"] == 80
    with pytest.raises(ValueError, match="complete pairs"):
        qwen_tables.summarize(rows[:-1])
    rows[-1]["elapsed_s"] = 1
    with pytest.raises(ValueError, match="Duplicate inference"):
        qwen_tables.summarize(rows)


def test_published_pairs():
    qwen_tables.main()
    with (qwen_tables.STUDY / "outcomes.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    zero, control, a, c3, d1 = qwen_tables.summarize(rows)[:5]
    assert zero["accepted"] == control["accepted"] == a["accepted"] == 7
    assert c3["accepted"] == d1["accepted"] == 7
    assert d1["gains_vs_zero"] == d1["losses_vs_zero"] == 1
    assert d1["executed"] == 15 and zero["executed"] == 17
    assert d1["changed"] == 0
    hits = {
        arm: {
            r["position"]
            for r in rows
            if r["arm"] == arm and r["status"] in qwen_tables.ACCEPTED
        }
        for arm in qwen_tables.ARMS
    }
    assert hits["json"] == hits["a"] == hits["c3"] == hits["d1"]
    assert len(hits["zero"] & hits["d1"]) == 6
