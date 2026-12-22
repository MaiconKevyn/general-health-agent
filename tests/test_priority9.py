from contextlib import closing
from decimal import Decimal
import sqlite3
from types import SimpleNamespace
from unittest.mock import Mock
import threading
import time

import pytest
from healthbench.prepare import digest
from research import parallel_r1, priority9 as p
from research.ablation_runner import protocol, store


def answer(**request):
    time.sleep(0.003)
    return store.response(
        dict(
            store.simulated(request),
            model="gpt-6-luna",
            tier="default",
            usage=dict(
                prompt_tokens=100,
                completion_tokens=100,
                prompt_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
            ),
        )
    )


def fixture(folder):
    inputs, hashes = {}, {}
    for name in ("ehrsql", "eicu"):
        path = folder / (name + ".sqlite")
        with closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE items(id INTEGER, color TEXT)")
        inputs[name] = [protocol.Input(path, "Count items", None) for _ in range(4)]
        hashes[path] = digest(path)
    cfg = dict(
        model="gpt-6-luna",
        max_calls=p.LIMIT,
        rep=1,
        arms=p.ARMS,
        positions={k: list(range(4)) for k in inputs},
        expected={"predictions": 56},
    )
    return cfg, inputs, hashes


def test_joint_fresh_and_resume(tmp_path):
    cfg, inputs, hashes = fixture(tmp_path)
    client = Mock()
    create = client.chat.completions.create
    create.side_effect = answer
    args = SimpleNamespace(source=None)
    for _ in range(2):
        with store.journal(tmp_path / "out", cfg) as log, parallel_r1.shared(log):
            p.collect(log, client, inputs, hashes, args)
            assert log.count("call") == log.count("attempt") == create.call_count == 42
            assert not log.get("prediction", "ehrsql/0/h14_nodoc")
            assert log.count("prediction") == 56
            assert log.get("prediction", "ehrsql/0/d1")["parent"] == store.fingerprint(
                log.get("prediction", "ehrsql/0/c3")["raw"]
            )
            assert log.get("stage", "ehrsql/0/h14_noind/draft")
            log.check_seal("generation")
            assert Decimal(log.get("complete", "generation")["usd"]) == Decimal(
                "0.00252"
            )


def test_spending_guard_includes_prior_calls_and_preserves_uncertainty(
    tmp_path, monkeypatch
):
    cfg, _, _ = fixture(tmp_path)
    gate, stop = threading.Lock(), threading.Event()
    client = Mock()
    client.chat.completions.create.side_effect = answer
    request = dict(
        response_format={
            "json_schema": {"name": "test", "schema": {"properties": {"sql": {}}}}
        }
    )
    with store.journal(tmp_path / "out", cfg) as log, gate:
        net = parallel_r1.Network(client, gate, stop)
        p.Meter(log, net, gate, stop).complete("first", request)
        meter = p.Meter(log, net, gate, stop)
        assert meter.spent == Decimal("0.00006")
        monkeypatch.setattr(p, "CAP", Decimal("0.132"))
        with pytest.raises(store.CallLimit):
            meter.complete("second", request)
        assert log.count("attempt") == 1
        log.put("attempt", "1", {}, "unknown")
        with pytest.raises(RuntimeError, match="Uncertain"):
            p.Meter(log, net, gate, stop)
    with pytest.raises(ValueError):
        p.cost({"usd": None})
    assert p.reserve({"large": "x" * 110000}) == Decimal("0.625")


def test_status_distinguishes_complete_questions(tmp_path):
    from research.priority9_status import snapshot

    cfg = dict(
        model="simulation",
        max_calls=100,
        rep=1,
        arms=p.ARMS,
        positions={"eicu": [1], "bird": [1, 10]},
        expected={"predictions": 25},
        p9={"workers": 24, "usd": "21"},
    )
    with store.journal(tmp_path / "run", cfg) as log:
        log.put("start", "0", {}, time.time())
        for ds, i, n in [("eicu", 1, 7), ("bird", 1, 9), ("bird", 10, 7)]:
            for arm in p.ARMS[:n]:
                log.put("prediction", protocol.case_key(ds, i, arm), {}, True)
        result = snapshot(tmp_path / "run")
        assert result["complete_questions"] == 2
        assert result["predictions"] == 23
        assert result["phase"] == "generating"
