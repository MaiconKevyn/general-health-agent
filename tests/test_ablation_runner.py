from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from healthbench import agent
from healthbench.prepare import digest
from research import ablation_plan as plan
from research.ablation_runner import arms, evaluate, protocol, store
from research.ablation_runner.__main__ import arguments, provider


def test_full_population_dependencies():
    rows = plan.verify()
    positions = {r["dataset"]: range(r["n"]) for r in rows}
    arms_list = protocol.selection(plan.ARMS)
    config = dict(arms=arms_list, positions=positions)
    assert protocol.describe(rows, config) == dict(
        cells=234, slots=260325, predictions=254050, unavailable=6275
    )
    assert protocol.selection(["h19", "d1", "g1"]) == [
        "c3",
        "d1",
        "g1",
        "h10",
        "h14",
        "h19",
    ]
    count = 0
    pairs = set()
    for name, i, order in protocol.schedule(positions, arms_list, 1):
        assert set(order) == set(plan.ARMS) and len(order) == 39
        pairs.add((name, i))
        for child, stage in plan.REUSE.items():
            assert order.index(stage.split(".")[0]) < order.index(child)
        count += sum(protocol.available(name, a) for a in order)
    assert len(pairs) == 6675 and count == 254050


def test_cli_offline_default(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sentinel")
    args = arguments(["plan"])
    assert args.model == "simulation"
    with provider(args.model) as client:
        assert client is None
    with pytest.raises(SystemExit):
        arguments(
            [
                "generate",
                "--out",
                "runs/test",
                "--inventory",
                "test",
                "--model",
                "gpt-6-luna",
            ]
        )
    with pytest.raises(SystemExit):
        arguments(["plan", "--variants", "a", "a"])
    with pytest.raises(ValueError):
        arguments(["status", "--out", str(tmp_path)])


def setup_run(tmp_path, variants=plan.ARMS):
    db = tmp_path / "demo.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript("""CREATE TABLE orders(id INTEGER PRIMARY KEY,category TEXT,opened DATE,closed DATE);
          INSERT INTO orders VALUES (1,'Orange','2025-01-01','2025-02-01');""")
    item = protocol.Input(db, "Count orders in 2025", None)
    selected = protocol.selection(variants)
    config = dict(
        model="simulation",
        max_calls=None,
        scope="smoke",
        rep=1,
        arms=selected,
        positions={"ehrsql": [0]},
        expected={"predictions": len(set(selected) - {"f6"})},
    )
    return config, dict(ehrsql=[item]), {db: digest(db)}, SimpleNamespace(source=None)


def test_all_sqlite_arms_and_resume(tmp_path, monkeypatch):
    cfg, inputs, hashes, args = setup_run(tmp_path)
    out = tmp_path / "run"
    seen = []
    mock = store.simulated

    def capture(request):
        data = json.loads(request["messages"][1]["content"])
        assert not set(data) & {
            "gold",
            "gold_sql",
            "answerable",
            "key",
            "id",
            "difficulty",
            "family",
            "development",
            "result",
            "dataset",
            "answer",
        }
        seen.append(data)
        return mock(request)

    monkeypatch.setattr(store, "simulated", capture)
    with store.journal(out, cfg) as log:
        protocol.generate(log, store.Transport(log), inputs, hashes, args)
        assert log.count("prediction") == 38
        assert all(
            log.get("prediction", f"ehrsql/0/{arm}")["final"]["invalid"] is False
            for arm in cfg["arms"]
            if arm != "f6"
        )
        assert log.count("call") == len(seen)
        assert log.get("call", "ehrsql/0/d1/0") is None
        assert log.get("call", "ehrsql/0/h9/1")
        for arm, parent in plan.REUSE.items():
            origin, stage = parent.split(".")
            source = log.get("prediction", f"ehrsql/0/{origin}")[stage]
            prediction = log.get("prediction", f"ehrsql/0/{arm}")
            assert prediction["parent"] == store.fingerprint(source)
        assert len([m for m in seen if "fields" in m]) == 1
        assert log.get("prediction", "ehrsql/0/f6") is None
        assert log.count("score") == 0
    monkeypatch.setattr(
        store, "simulated", lambda _: pytest.fail("duplicate generation")
    )
    with store.journal(out, cfg) as log:
        protocol.generate(log, store.Transport(log), inputs, hashes, args)
        assert log.count("call") == len(seen)
        damaged = {
            "ehrsql": [protocol.Input(next(iter(hashes)), "Different question", None)]
        }
        with pytest.raises(ValueError, match="Stale"):
            protocol.generate(log, store.Transport(log), damaged, hashes, args)
    with pytest.raises(ValueError, match="configuration"):
        with store.journal(out, dict(cfg, rep=2)):
            pass


def test_crash_after_answer_replays_first_stage(tmp_path, monkeypatch):
    cfg, inputs, hashes, args = setup_run(tmp_path, ["h9"])
    out = tmp_path / "run"
    original = arms.h9.predict
    monkeypatch.setattr(arms.h9, "predict", Mock(side_effect=KeyboardInterrupt))
    with store.journal(out, cfg) as log:
        with pytest.raises(KeyboardInterrupt):
            protocol.generate(log, store.Transport(log), inputs, hashes, args)
        assert log.count("stage") == log.count("call") == 1
        first = log.get("call", "ehrsql/0/h9/0")
        with pytest.raises(ValueError, match="Resume"):
            evaluate.score(log, args)
    monkeypatch.setattr(arms.h9, "predict", original)
    with store.journal(out, cfg) as log:
        protocol.generate(log, store.Transport(log), inputs, hashes, args)
        assert log.count("attempt") == 2
        assert first == log.get("call", "ehrsql/0/h9/0")


def test_pending_request_cap_and_corruption(tmp_path):
    cfg = dict(model="gpt-6-luna", max_calls=2)
    req = dict(
        messages=[], response_format=agent.FORMAT, model=cfg["model"], store=False
    )
    fake = Mock()
    api = fake.chat.completions.create
    api.side_effect = TimeoutError
    with store.journal(tmp_path, cfg) as log:
        with pytest.raises(TimeoutError):
            store.Transport(log, fake).complete("item", req)
    api.side_effect = None
    api.return_value = store.response(
        dict(store.simulated(req), model=cfg["model"], tier="default")
    )
    with store.journal(tmp_path, cfg) as log:
        with pytest.raises(RuntimeError, match="Uncertain"):
            store.Transport(log, fake).complete("item", req)
        assert api.call_count == 1
        tr = store.Transport(log, fake, retry=True)
        record = tr.complete("item", req)
        assert tr.complete("item", req) == record
        assert api.call_count == 2
        with pytest.raises(store.CallLimit):
            tr.complete("new", req)
        with pytest.raises(ValueError, match="Stale"):
            tr.complete("item", dict(req, messages=["drift"]))
        log.db.execute("UPDATE events SET payload='{}' WHERE kind='call'")
        with pytest.raises(ValueError, match="Corrupt"):
            tr.complete("item", req)


def test_score_uses_final_predictions_and_separate_denominators(tmp_path, monkeypatch):
    cfg, inputs, hashes, args = setup_run(tmp_path, ["d1"])
    out = tmp_path / "run"
    monkeypatch.setattr(evaluate, "references", lambda *_: [(object(), None)])

    def assess(case, ref, pred, db, judge):
        assert "grounding" in pred
        return dict(
            status="correct_sql", answerable=True, correct=True, attempt=True, cm=0.5
        )

    monkeypatch.setattr(evaluate, "assess", assess)
    with store.journal(out, cfg) as log:
        protocol.generate(log, store.Transport(log), inputs, hashes, args)
        evaluate.score(log, args)
        monkeypatch.setattr(evaluate, "assess", Mock(side_effect=AssertionError))
        evaluate.score(log, args)
        evaluate.report(log)
    doc = json.loads((out / "summary.json").read_text())
    assert doc["simulation"] and doc["total_calls"] == 1
    last = doc["cells"][-1]
    assert last["incremental"] == {} and last["with_parents"]["calls"] == 1
    assert (
        last["cm_pct"] == 50 and last["ex_pct"] == 100 and last["refusal_pct"] is None
    )
    correct = assess(None, None, dict(grounding=None), None, None)
    refusal = dict(
        status="correct_abstention",
        answerable=False,
        correct=True,
        attempt=False,
        cm=None,
    )
    pair = evaluate.summary(
        [correct, dict(refusal, correct=False, status="invalid")],
        [dict(correct, correct=False), refusal],
    )
    assert pair["ex_pct"] == 100 and pair["refusal_pct"] == 0
    assert pair["paired"] == dict(
        ex=dict(gains=1, losses=0), refusal=dict(gains=0, losses=1)
    )


def test_subset_extension_requires_identical_prompts_and_repetition(
    tmp_path, monkeypatch
):
    cfg, inputs, hashes, args = setup_run(tmp_path, ["d1"])
    cfg.update(
        protocol="R1",
        runtime=protocol.runtime(),
        seed=1,
        audit="fixed",
        inputs={"ehrsql": "snapshot"},
    )
    out = tmp_path / "sample"
    with store.journal(out, cfg) as log:
        protocol.generate(log, store.Transport(log), inputs, hashes, args)
    extended = dict(cfg, positions={"ehrsql": [0, 1]}, expected=dict(predictions=4))
    original = inputs["ehrsql"][0]
    inputs["ehrsql"].append(protocol.Input(original.path, "Total orders?", None))
    with (
        store.reuse_source(out, extended) as source,
        store.journal(tmp_path / "larger", extended) as log,
    ):
        protocol.generate(
            log, store.Transport(log, source=source), inputs, hashes, args
        )
        assert log.count("attempt") == 1
        assert log.count("call") == 2
        assert log.get("call", "ehrsql/0/c3/0")["reused_from"] == source.identity
        assert evaluate.calls(log)["ehrsql", "c3"]["reused"] == 1
        assert (
            log.get("prediction", "ehrsql/0/d1")["final"]["sql"]
            == source.get("prediction", "ehrsql/0/d1")["final"]["sql"]
        )
    for changed in (
        dict(rep=2),
        dict(model="gpt-6-luna"),
        dict(inputs={"ehrsql": "changed"}),
    ):
        with pytest.raises(ValueError, match="Incompatible"):
            with store.reuse_source(out, dict(cfg, **changed)):
                pass
    with (
        store.reuse_source(out, extended) as source,
        store.journal(tmp_path / "mismatch", extended) as log,
    ):
        inputs["ehrsql"][0] = inputs["ehrsql"][1]
        with pytest.raises(ValueError, match="Stale"):
            protocol.generate(
                log, store.Transport(log, source=source), inputs, hashes, args
            )
        assert log.count("attempt") == 0


def test_compiler_repair_once_and_cumulative_budget(tmp_path, monkeypatch):
    cfg, inputs, hashes, args = setup_run(tmp_path, ["g1", "d1"])
    out = tmp_path / "one"
    original = store.simulated

    def repair(request):
        body = original(request)
        prompt = json.loads(request["messages"][1]["content"])
        if "compiler_error" not in prompt:
            body["content"] = json.dumps(dict(sql="SELECT bad_column FROM orders"))
        return body

    monkeypatch.setattr(store, "simulated", repair)
    with store.journal(out, dict(cfg, max_calls=1)) as log:
        with pytest.raises(store.CallLimit):
            protocol.generate(log, store.Transport(log), inputs, hashes, args)
        assert log.count("attempt") == 1 and log.count("prediction") in (1, 2)
    with store.journal(out, dict(cfg, max_calls=2)) as log:
        protocol.generate(log, store.Transport(log), inputs, hashes, args)
        assert log.count("attempt") == 2
        review = log.get("prediction", "ehrsql/0/g1")["raw"]
        assert review["revised"] and review["final_check"]["status"] == "ok"
        assert (
            log.get("prediction", "ehrsql/0/d1")["final"]["sql"]
            == "SELECT bad_column FROM orders"
        )
        assert log.count("cap") == 2
    with closing(sqlite3.connect(out / "journal.sqlite")) as db:
        db.execute("DELETE FROM events WHERE kind='call'")
        db.commit()
    with pytest.raises(ValueError, match="journal"):
        with store.journal(out):
            pass


def test_isolated_writers_and_scope():
    samples = [protocol.Input(i // 2, str(i), None) for i in range(4)]
    flags = [True, False, False, True]
    assert protocol.positions("per-db", samples, flags) == [0, 2]
    assert protocol.positions("development", samples, flags) == [0, 3]
    assert protocol.positions("other", samples, flags) == [1, 2]
    assert protocol.positions("full", samples, flags) == list(range(4))


def test_writer_lock(tmp_path):
    with store.journal(tmp_path, dict(model="simulation", max_calls=None)):
        with pytest.raises(BlockingIOError):
            with store.journal(tmp_path):
                pass
