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


@pytest.mark.parametrize("second_timeout", [True, False])
def test_single_approved_retry(tmp_path, second_timeout):
    cfg, _, _ = fixture(tmp_path)
    gate = threading.Lock()
    client = Mock()
    create = client.chat.completions.create
    req = dict(
        response_format={
            "json_schema": {"name": "test", "schema": {"properties": {"sql": {}}}}
        }
    )
    with store.journal(tmp_path / "real", cfg) as log, gate:

        def make():
            stop = threading.Event()
            return p.Meter(log, parallel_r1.Network(client, gate, stop), gate, stop)

        create.side_effect = TimeoutError()
        with pytest.raises(TimeoutError):
            make().complete("target", req)
        token = p.checkpoint(log)
        with pytest.raises(ValueError, match="Changed checkpoint"):
            p.approve_one(log, "mismatch")
        p.approve_one(log, token)
        p.approve_one(log, token)
        with pytest.raises(ValueError, match="Stale"):
            make().complete("target", dict(req, extra=1))
        assert create.call_count == 1
        if second_timeout:
            with pytest.raises(TimeoutError):
                make().complete("target", req)
            with pytest.raises(RuntimeError, match="Uncertain retry"):
                make()
            assert create.call_count == 2
        else:
            create.side_effect = answer
            meter = make()
            assert meter.at_risk == Decimal("0.625")
            meter.complete("target", req)
            make().complete("target", req)
            assert create.call_count == 2
            make().complete("new", req)
            assert create.call_count == 3 and log.count("call") == 2
            assert log.count("attempt") == 3 and log.count("intent") == 2


def test_parallel_recovery_keeps_history_and_seals(tmp_path):
    cfg, inputs, hashes = fixture(tmp_path)
    client = Mock()
    create = client.chat.completions.create
    args = SimpleNamespace(source=None)
    first = threading.Event()

    def timeout_once(**request):
        if not first.is_set():
            first.set()
            raise TimeoutError
        return answer(**request)

    create.side_effect = timeout_once
    folder = tmp_path / "run"
    with store.journal(folder, cfg) as log, parallel_r1.shared(log):
        with pytest.raises((TimeoutError, InterruptedError)):
            p.collect(log, client, inputs, hashes, args)
        assert log.count("attempt") == log.count("call") + 1
        token = p.checkpoint(log)
        original = list(log.db.execute("select * from events"))
    create.side_effect = answer
    with store.journal(folder, cfg) as log, parallel_r1.shared(log):
        p.approve_one(log, token)
        p.collect(log, client, inputs, hashes, args)
        assert log.count("attempt") == create.call_count == 43
        assert log.count("call") == log.count("intent") == 42
        assert log.count("prediction") == 56
        assert set(original) <= set(log.db.execute("select * from events"))
        log.check_seal("generation")
        assert log.get("complete", "generation")["uncertain_reserve"] == "0.625"


@pytest.mark.parametrize("outcome", ["ok", "exhausted", "other", "budget"])
def test_grant_counts_existing_and_future_timeouts(tmp_path, monkeypatch, outcome):
    from openai import APITimeoutError

    cfg, _, _ = fixture(tmp_path)
    gate = threading.Lock()
    client = Mock()
    create = client.chat.completions.create
    req = dict(
        response_format={
            "json_schema": {"name": "test", "schema": {"properties": {"sql": {}}}}
        }
    )
    with store.journal(tmp_path / "real", cfg) as log, gate:

        def make():
            stop = threading.Event()
            return p.Meter(log, p.TimeoutNetwork(client, gate, stop), gate, stop)

        timeout = APITimeoutError(request=Mock(headers={}))
        create.side_effect = timeout
        with pytest.raises(p.ProviderTimeout):
            make().complete("first", req)
        p.approve_one(log, p.checkpoint(log))
        create.side_effect = answer
        make().complete("first", req)
        create.side_effect = timeout
        with pytest.raises(p.ProviderTimeout):
            make().complete("second", req)
        token = p.checkpoint(log)
        with pytest.raises(ValueError):
            p.approve_timeouts(log, "wrong", 3)
        p.approve_timeouts(log, token, 3)
        p.approve_timeouts(log, token, 3)
        with pytest.raises(ValueError):
            p.approve_timeouts(log, token, 2)
        m = make()
        assert m.at_risk == Decimal("1.25")
        if outcome == "other":
            create.side_effect = ValueError("bad")
            with pytest.raises(ValueError, match="bad"):
                m.complete("second", req)
            assert create.call_count == 4
        elif outcome == "budget":
            monkeypatch.setattr(p, "CAP", Decimal("1.38"))
            with pytest.raises(store.CallLimit):
                m.complete("second", req)
            assert create.call_count == 3
        elif outcome == "exhausted":
            with pytest.raises(p.ProviderTimeout):
                m.complete("second", req)
            assert create.call_count == 6
            assert log.count("recovery") == 4
            with pytest.raises(RuntimeError, match="Uncertain retry"):
                make()
        else:
            create.side_effect = [timeout, answer(**req), timeout, answer(**req)]
            m.complete("second", req)
            make().complete("third", req)
            assert log.count("attempt") == 7
            assert log.count("call") == 3
            assert make().at_risk == Decimal("2.5")
            create.side_effect = timeout
            with pytest.raises(p.ProviderTimeout):
                make().complete("fourth", req)
            assert create.call_count == 8


def test_concurrent_timeouts_share_grant(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from openai import APITimeoutError

    cfg, _, _ = fixture(tmp_path)
    gate = threading.Lock()
    client = Mock()
    create = client.chat.completions.create
    req = dict(
        response_format={
            "json_schema": {"name": "test", "schema": {"properties": {"sql": {}}}}
        }
    )

    def make():
        stop = threading.Event()
        return p.Meter(log, p.TimeoutNetwork(client, gate, stop), gate, stop)

    with store.journal(tmp_path / "real", cfg) as log, parallel_r1.shared(log):
        with gate:
            for stage in ("first", "pending"):
                create.side_effect = APITimeoutError(request=Mock(headers={}))
                with pytest.raises(p.ProviderTimeout):
                    make().complete(stage, req)
                if stage == "first":
                    p.approve_one(log, p.checkpoint(log))
                else:
                    p.approve_timeouts(log, p.checkpoint(log), 3)
                create.side_effect = answer
                make().complete(stage, req)
            meter = make()
        barrier = threading.Barrier(2, timeout=3)

        def overlap(**request):
            if create.call_count <= 6:
                barrier.wait()
                raise APITimeoutError(request=Mock(headers={}))
            return answer(**request)

        create.side_effect = overlap

        def submit(stage):
            with gate:
                return meter.complete(stage, req)

        with ThreadPoolExecutor(2) as pool:
            assert len(list(pool.map(submit, ("a", "b")))) == 2
        assert log.count("call") == 4 and log.count("recovery") == 4
        assert meter.at_risk == Decimal("2.5")
        assert create.call_count == 8
