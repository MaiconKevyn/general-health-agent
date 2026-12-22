from contextlib import closing
import sqlite3
import time
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from research import parallel_r1, ablation_plan
from research.ablation_runner import store, protocol
from healthbench.prepare import digest


def test_parallel_shared_catalog_and_resume(tmp_path):
    data = []
    hashes = {}
    for index in range(3):
        file = tmp_path / f"{index}.sqlite"
        with closing(sqlite3.connect(file)) as db:
            db.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, color TEXT)")
        hashes[file] = digest(file)
        data.extend([protocol.Input(file, "Count items", None)] * 2)
    name = "ehrsql"
    cfg = dict(
        model="gpt-6-luna",
        max_calls=260,
        rep=1,
        arms=list(ablation_plan.ARMS),
        positions={name: list(range(6))},
        expected=dict(predictions=6 * 38),
    )
    inputs = {name: data}
    args = SimpleNamespace(source=None, retry_uncertain=False)
    client = Mock()

    def answer(**request):
        time.sleep(0.004)
        return store.response(
            dict(store.simulated(request), model=cfg["model"], tier="default")
        )

    create = client.chat.completions.create
    create.side_effect = answer
    with store.journal(tmp_path / "run", cfg) as log, parallel_r1.shared(log):
        parallel_r1.collect(log, client, inputs, hashes, args, 6)
        assert log.count("attempt") == log.count("call") == create.call_count
        assert log.count("prediction") == 6 * 38
        assert (
            log.db.execute(
                "select count(*) from events where kind='call' and key like 'catalog/%'"
            ).fetchone()[0]
            == 1
        )
    create.reset_mock()
    with store.journal(tmp_path / "run", cfg) as log, parallel_r1.shared(log):
        parallel_r1.collect(log, client, inputs, hashes, args, 4)
        create.assert_not_called()
    with (
        store.journal(tmp_path / "limit", dict(cfg, max_calls=2)) as log,
        parallel_r1.shared(log),
    ):
        with pytest.raises(store.CallLimit):
            parallel_r1.collect(log, client, inputs, hashes, args, 6)
        assert log.count("attempt") == 2


def test_parallel_timeout_drains_and_guards_pending(tmp_path):
    path = tmp_path / "case.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE places(name TEXT)")
    inputs = {"ehrsql": [protocol.Input(path, q, None) for q in ("first", "second")]}
    cfg = dict(
        model="gpt-6-luna",
        max_calls=2,
        rep=1,
        arms=["a"],
        positions={"ehrsql": [0, 1]},
        expected=dict(predictions=2),
    )
    client = Mock()

    def failure(**request):
        if "first" in request["messages"][1]["content"]:
            time.sleep(0.02)
            raise TimeoutError
        time.sleep(0.04)
        return store.response(
            dict(store.simulated(request), model=cfg["model"], tier="default")
        )

    create = client.chat.completions.create
    create.side_effect = failure
    args = SimpleNamespace(source=None, retry_uncertain=False)
    with store.journal(tmp_path / "run", cfg) as log, parallel_r1.shared(log):
        with pytest.raises(TimeoutError):
            parallel_r1.collect(log, client, inputs, {path: digest(path)}, args, 2)
        assert log.count("attempt") == 2 and log.count("call") == 1
        assert log.get("complete", "generation") is None
    with (
        store.journal(tmp_path / "run", dict(cfg, max_calls=3)) as log,
        parallel_r1.shared(log),
    ):
        with pytest.raises(RuntimeError, match="Uncertain delivery"):
            parallel_r1.collect(log, client, inputs, {path: digest(path)}, args, 2)
        assert create.call_count == 2


def test_pilot_forecast_population_and_reuse():
    from research import luna_pilot as pilot
    from collections import Counter

    weights = pilot.weights()
    total = Counter()
    for (name, _), weight in weights.items():
        total[name] += weight
    assert total == pilot.SIZES
    history = pilot.history()
    assert history["spider", "c3"]["calls"] == 1034
    assert history["sihrd9", "h3"]["calls"] == 76
    assert history["sihrd9", "h9"]["calls"] == 800
    assert history["sihrd9", "h16"]["calls"] == 548
    assert ("spider", "d1") not in history
