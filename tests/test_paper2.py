from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace

import pytest

from healthbench.prepare import digest
from research import ablation_plan as plan, h78_catalog
from research.ablation_runner import evaluate, protocol, store
from research.ablation_runner.__main__ import arguments
from research.paper2 import CORE, GROUPS, PAIRS, Paper2, StudySchema


def test_protocol_and_executable_contrasts():
    rows = Paper2.verify(checkout=True)
    assert len(rows) == len({(r["version"], r["dataset"]) for r in rows}) == 252
    assert len({r["definition"] for r in rows}) == 42
    assert sum(len(g.split()) for g in GROUPS.values()) == 42
    historical = {(r["version"], r["dataset"]): r for r in plan.verify()}
    for r in rows:
        old = historical.get((r["version"], r["dataset"]))
        if old:
            for k in ("control", "reuse", "definition"):
                assert r[k] == old[k]
    positions = {r["dataset"]: range(r["n"]) for r in rows}
    config = dict(positions=positions, arms=Paper2.arms)
    assert protocol.describe(rows, config, Paper2) == dict(
        cells=252, slots=280350, predictions=264593, unavailable=15757
    )
    assert len(CORE) == 16
    assert set(Paper2.groups) == {"core", "RQ1", "RQ2", "RQ3", "RQ4", "RQ5"}
    for pair in PAIRS:
        args = arguments(["plan", "--group", pair["rq"]], Paper2)
        assert args.model == "simulation"
        assert {pair["intervention"], pair["control"]} <= set(args.variants)
        for name in positions:
            if pair["scope"] in (
                "all",
                "undocumented" if name in plan.CLINICAL else "documented",
            ):
                assert not any(
                    Paper2.unavailable(name, pair[k])
                    for k in ("intervention", "control")
                )
    assert protocol.selection(["h14_nodoc"], Paper2) == ["h10_nodoc", "h14_nodoc"]
    assert protocol.selection(["h14_noind"], Paper2) == ["h14_noind"]
    with pytest.raises(SystemExit):
        arguments(["plan", "--variants", "h14_nodoc"])
    with pytest.raises(SystemExit):
        arguments(["plan", "--variants", "h14", "--group", "RQ3"], Paper2)


def fixture(tmp_path, name, variants):
    path = tmp_path / "test.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""CREATE TABLE stays(id INTEGER PRIMARY KEY, ward TEXT);
            INSERT INTO stays VALUES (1,'Rose'),(2,'Rose'),(3,'Palm');""")
    item = protocol.Input(path, "Count stays by ward", None)
    cfg = dict(
        model="simulation",
        max_calls=None,
        scope="smoke",
        rep=1,
        positions={name: [0]},
        arms=protocol.selection(variants, Paper2),
    )
    cfg["expected"] = protocol.describe(Paper2.verify(), cfg, Paper2)
    return cfg, {name: [item]}, {path: digest(path)}, SimpleNamespace(source=None)


DOC = {"test": {"stays": {"ward": "documented marker"}}}


def test_source_removal_before_retrieval_and_review(tmp_path):
    cfg, _, hashes, _ = fixture(tmp_path, "spider", ["h14"])
    with store.journal(tmp_path / "run", cfg) as log:
        base = StudySchema(
            "spider", *next(iter(hashes.items())), None, store.Transport(log), DOC
        )
        full = base.catalog
        masked = base.nodoc.catalog
        manual = base.noind.catalog
        assert len({full[0], masked[0], manual[0]}) == 3
        assert base.graph is base.noind.graph is base.nodoc.graph
        key = "stays.ward"
        assert full[1][key]["documented"] == manual[1][key]["documented"]
        assert full[1][key]["inferred"] == masked[1][key]["inferred"]
        for k in ("declared", "observed"):
            assert full[1][key][k] == masked[1][key][k] == manual[1][key][k]
        assert not any("documented" in row for row in masked[1].values())
        assert not any("inferred" in row for row in manual[1].values())
        assert "documented" in full[2].lookup("ward")[key]
        assert "inferred" in masked[2].lookup("ward")[key]
        assert "inferred" not in manual[2].lookup("ward")[key]


@pytest.mark.parametrize(
    "name,variants",
    [
        ("spider", ["h10", "h14", "h14_nodoc", "h14_noind"]),
        ("spider", ["h14_noind"]),
        ("ehrsql", ["h14_noind", "h14_nodoc"]),
    ],
)
def test_independent_drafts_no_leaks_and_resume(tmp_path, monkeypatch, name, variants):
    cfg, inputs, hashes, args = fixture(tmp_path, name, variants)
    monkeypatch.setattr(h78_catalog, "public", lambda dataset: DOC)
    sent = {}
    original = store.Transport.complete

    def capture(self, key, request):
        sent[key] = json.dumps(request["messages"])
        return original(self, key, request)

    monkeypatch.setattr(store.Transport, "complete", capture)
    for _ in range(2):
        with store.journal(tmp_path / "run", cfg) as log:
            protocol.generate(log, store.Transport(log), inputs, hashes, args, Paper2)
            assert log.count("prediction") == cfg["expected"]["predictions"]
            assert log.count("call") == len(sent)
            draft = log.get("stage", name + "/0/h14_noind/draft")
            assert log.get("prediction", name + "/0/h14_noind")[
                "parent"
            ] == store.fingerprint(draft)
            assert evaluate.calls(log)[name, "h14_noind"]["calls"] >= 1
            if "h14" in variants:
                raw = log.get("prediction", "spider/0/h10_nodoc")["raw"]
                assert log.get("prediction", "spider/0/h14_nodoc")[
                    "parent"
                ] == store.fingerprint(raw)
                assert "documented marker" in sent["spider/0/h10/0"]
                assert "sample field" in sent["spider/0/h10_nodoc/0"]
            else:
                assert not any(k.startswith("catalog/") for k in sent)
    for key, prompt in sent.items():
        if "_nodoc" in key:
            assert name == "spider" and "documented marker" not in prompt
        if "_noind" in key:
            assert "sample field" not in prompt
    if name == "spider":
        assert "documented marker" in sent["spider/0/h14_noind_draft/0"]
    else:
        assert len(sent) == 1 and "semantic_catalog" not in next(iter(sent.values()))


def test_rq5_uses_full_arm_only_where_documentation_absent():
    rows = {"d1": [False, True], "h14": [True, True], "h14_nodoc": [True, False]}

    def get(kind, key):
        _, i, a = key.split("/")
        return dict(
            correct=rows[a][int(i)], answerable=True, cm=0, status="ok", attempt=True
        )

    cfg = dict(positions={"spider": [0, 1], "eicu": [0, 1]}, arms=list(rows))
    pairs = Paper2.contrasts(SimpleNamespace(config=cfg, get=get))
    out = {
        (r["dataset"], r["intervention"]): r["ex"] for r in pairs if r["rq"] == "RQ5"
    }
    assert out == {
        ("spider", "h14_nodoc"): dict(gains=1, losses=1, n=2, delta_pp=0),
        ("spider", "h14"): dict(gains=1, losses=0, n=2, delta_pp=50),
        ("eicu", "h14"): dict(gains=1, losses=0, n=2, delta_pp=50),
    }


def test_contrast_strata_use_source_positions():
    def get(kind, key):
        _, i, a = key.split("/")
        return dict(
            correct=a == "b", answerable=i == "7", cm=0, status="ok", attempt=True
        )

    cfg = dict(
        positions={"ehrsql": [7, 3]},
        arms=["a", "b"],
        scope="full",
        development={"ehrsql": [3]},
    )
    (pair,) = Paper2.contrasts(SimpleNamespace(config=cfg, get=get))
    assert pair["other"]["ex"]["delta_pp"] == 100
    assert pair["development"]["ex"]["delta_pp"] is None
    assert pair["development"]["refusal"]["gains"] == 1
    assert pair["other"]["refusal"]["n"] == 0
