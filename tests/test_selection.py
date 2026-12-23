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
