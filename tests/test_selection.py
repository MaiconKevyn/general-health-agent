"""The preflight for the selected agent never permits a second paid baseline."""

from types import SimpleNamespace

import pytest

from ablation.journal import Client, fingerprint, journal
from ablation.selection import Selection
from ablation.replay import MODEL


def test_exact_source_or_stop_before_sending(tmp_path, provider):
    remote = provider({"sql": None})
    request = dict(model=MODEL, store=False, messages=[])
    with journal(tmp_path) as log:
        client = Client(log, remote, 2)
        for digest, message in (
            ("changed", "differs"),
            (fingerprint(request), "No earlier"),
        ):
            scope = client.scope("set/1", draft=(digest, "set/1/c3/0"))
            with client.gate, pytest.raises(ValueError, match=message):
                scope.chat.completions.create(**request)
        assert not remote.requests and not log.count("intent")


def test_prefer_same_c3_then_identical_supplement():
    archive = Selection.__new__(Selection)
    request = {"model": MODEL, "question": "a"}
    prior = {"model": MODEL, "id": "first"}
    extra = {"model": MODEL, "id": "second"}
    archive.prior = SimpleNamespace(
        matches=lambda stage, r: stage == "set/1/c3/0" and r == request,
        payload=lambda kind, key: prior,
    )
    saved = {f"set/{i}/{fingerprint(request)}": extra for i in (1, 2)}
    archive.get = lambda kind, key: saved.get(key)
    assert archive.answered("set/1", request)[1] == prior
    assert archive.answered("set/2", request)[1] == extra
    assert archive.answered("set/3", request) is None
    assert archive.answered("set/2", dict(request, question="b")) is None


def test_unconfirmed_call_stops_new_payments_on_resume(tmp_path, provider):
    remote = provider({"sql": None})
    with journal(tmp_path) as log:
        log.put("intent", "set/1/interrupted", 123)
        client = Client(log, remote, 2)
        request = {"model": MODEL, "store": False}
        with client.gate, pytest.raises(RuntimeError, match="no confirmed answer"):
            client.create("set/2", request)
        assert not remote.requests


def test_budget_waits_for_an_outstanding_request_and_charges_actual_usage(
    tmp_path, provider
):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    request = {"model": MODEL, "store": False}
    remote = provider({"sql": None})
    create = remote.create
    started, ready = threading.Event(), threading.Event()

    def respond(**kwargs):
        started.set()
        assert ready.wait(5)
        return create(**kwargs)

    remote.create = respond
    with journal(tmp_path) as log, ThreadPoolExecutor(max_workers=2) as pool:
        client = Client(log, remote, 0.06)

        def send(key):
            with client.gate:
                if key == "set/2":
                    ready.set()
                client.create(key, request)

        first = pool.submit(send, "set/1")
        assert started.wait(5)
        second = pool.submit(send, "set/2")
        first.result(timeout=5)
        second.result(timeout=5)
        assert len(remote.requests) == 2
        assert 0 < client.spent < 0.06 and client.unknown == 0


def test_reuse_prefers_d1_and_keeps_same_question_and_invalid_flag(tmp_path):

    archive = Selection.__new__(Selection)
    with journal(tmp_path / "a") as p, journal(tmp_path / "b") as extra:
        archive.prior = SimpleNamespace(db=p.db)
        archive.extra = extra.db
        for key, invalid in (
            ("set/1/c3", False),
            ("set/1/d1", False),
            ("set/1/h10", True),
            ("set/10/d1", False),
        ):
            p.put("prediction", key, {"final": {"sql": None, "invalid": invalid}})
            p.put(
                "score",
                key,
                {"status": "invalid" if invalid else "missed", "origin": key},
            )
        extra.put("prediction", "set/1/repair", {"sql": None, "signal": "abstained"})
        extra.put("score", "set/1/repair", {"refused": True})
        extra.put("prediction", "set/1/cpt_noval", {"sql": "SELECT 1", "signal": "ok"})
        extra.put("score", "set/1/cpt_noval", {"refused": False})
        saved = archive.scored("set/1")
        assert saved[None, False]["origin"] == "set/1/d1"
        assert saved[None, False]["refused"] and not saved[None, True]["refused"]
        assert saved["SELECT 1", False] == {"refused": False}
        assert not archive.scored("set/2")


def test_full_comparison_is_paired_and_counts_reproduce_the_decision():
    from ablation import report
    from decimal import Decimal

    runs = {r.name: r for r in report.load()}
    run = runs["selection"]
    assert sum(map(len, run.cells.values())) == 20025
    usage = report.read(report.RESULTS / "selection/usage.csv")
    assert {r["dataset"] for r in usage} == set(report.DATASETS)
    assert len(usage) == len(report.DATASETS)
    for r in usage:
        d = r["dataset"]
        assert run.cells[d, "d1"] == runs["full"].cells[d, "d1"]
        n = int(r["questions"])
        assert (
            n
            == len(run.cells[d, "d1"])
            == int(r["c3"]) + int(r["supplement"]) + int(r["new_drafts"])
        )
        assert int(r["reviews"]) == sum(
            int(r[k]) for k in ["sql_error", "empty", "all_null"]
        )
        assert int(r["calls"]) == int(r["new_drafts"]) + int(r["reviews"]) - int(
            r["reviews_reused"]
        )
        for arm in ("selected-draft", "selected-v1"):
            _, _, ex, ref = run.pair(d, arm, "d1")
            assert len(ex) + len(ref) == n
        _, _, ex, ref = run.pair(d, "selected-v1", "selected-draft")
        assert (0, 1) not in [*ex.values(), *ref.values()]
    assert sum(int(r["scores_reused"]) for r in usage) == 18208
    assert sum(int(r["calls"]) for r in usage) == 3005
    assert sum(Decimal(r["usd"]) for r in usage) == Decimal("1.48805834")
    ex, ref, blocks = [], [], []
    for name in report.HEALTH:
        _, _, answers, other = run.pair(name, "selected-v1", "d1")
        ex.extend(answers.values())
        ref.extend(other.values())
        blocks.append(run.blocks(name, answers))
    assert (len(ex), ex.count((1, 0)), ex.count((0, 1))) == (3733, 121, 131)
    assert (len(ref), ref.count((1, 0)), ref.count((0, 1))) == (1408, 44, 12)
    point, low, high = report.mean_effect(blocks)
    assert (round(point, 2), round(low, 2), round(high, 2)) == (-0.49, -1.47, 0.46)
    assert low < 0 < high
    assert 100 * sum(a - b for a, b in ref) >= -len(ref)
