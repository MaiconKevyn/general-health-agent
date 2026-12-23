"""Regression checks for the two collections, using only public or synthetic rows."""

from argparse import Namespace
from hashlib import sha256
import json
import sqlite3
import subprocess

import pytest

from ablation import families, frozen, report, run
from ablation.journal import journal

DEFS = report.read(report.ROOT / "ablation/contrasts.csv")


def pairs(dataset, names, family="group"):
    for name in names:
        yield dict(
            dataset=dataset,
            config=name,
            question="1",
            answerable="1",
            family=family,
            correct="1",
        )


def test_literal_nodoc_wins_over_alias_and_triage_keeps_every_pair():
    names = ["h10_nodoc", "repair", "cpt_noval"]
    rows = [r for d in report.DATASETS for r in pairs(d, names)]
    triage = report.Run("triage", rows)
    actual = list(report.contrasts([triage], DEFS))
    assert len(actual) == 12
    assert {r["observed"] for r in actual} == {
        "repair-h10_nodoc",
        "h10_nodoc-cpt_noval",
    }
    means = list(report.effects([triage], DEFS))
    assert len(means) == 2 and all(
        r["datasets"] == "+".join(report.HEALTH) for r in means
    )
    both = report.Run("both", [*pairs("eicu", ["h10", "h10_nodoc"])])
    assert both.resolve("eicu", "h10_nodoc") == "h10_nodoc"
    assert (
        report.Run("legacy", pairs("eicu", ["h10"])).resolve("eicu", "h10_nodoc")
        == "h10"
    )


def test_documented_source_comparison_and_transfer_have_distinct_populations():
    rows = report.read(report.RESULTS / "effects.csv")
    historical = [r for r in rows if r["run"] == "development"]
    assert not any(
        r["intervention"] == "h14_nodoc" and r["control"] == "h14_noind"
        for r in historical
    )
    assert {r["population"] for r in historical if r["rq"] == "RQ5"} == {
        "ehr",
        "health",
    }
    by_dataset = report.read(report.RESULTS / "contrasts.csv")
    contrast = [
        r for r in by_dataset if r["run"] == "development" and r["family"] == "paper"
    ]
    assert len(contrast) == 67
    assert {
        r["dataset"]
        for r in contrast
        if r["intervention"] == "h14_nodoc" and r["control"] == "h14_noind"
    } == set(report.SCOPES["documented"])


def test_only_two_sets_decide_the_vote():
    rows = []
    for d in report.DATASETS:
        for row in pairs(d, ["vote", "h10_nodoc", "d1"]):
            if (d in report.VOTE_HEALTH) != (row["config"] == "vote"):
                row["correct"] = "0"
            rows.append(row)
            if d in report.EHR:
                rows.append(
                    dict(
                        row,
                        answerable="0",
                        question="2",
                        family="",
                        correct=str(int(d != "mimic_iii" and row["config"] == "vote")),
                    )
                )
    experiment = report.Run("full", rows)
    effects = [
        r for r in report.effects([experiment], DEFS) if r["intervention"] == "vote"
    ]
    assert len(effects) == 2
    assert {r["control"]: r["vote_decision"] for r in effects} == {
        "h10_nodoc": "fica",
        "d1": "",
    }
    for effect in effects:
        assert effect["datasets"] == "mimic_iii+sihrd9"
        assert effect["delta_pp"] == "100.00" and effect["refusal_pp"] == "0.00"
    labels = {
        r["dataset"]: r["population"]
        for r in report.contrasts([experiment], DEFS)
        if r["intervention"] == "vote"
    }
    assert labels["spider"] == "secondary"
    assert {d for d in labels if labels[d] == "exploratory"} == {
        "ehrsql",
        "eicu",
        "bird",
    }


def test_spelling_control_is_reported_for_all_six():
    rows = [r for d in report.DATASETS for r in pairs(d, ["h10_nodoc", "cpt_noground"])]
    result = list(report.contrasts([report.Run("x", rows)], DEFS))
    assert len(result) == 6 and all(
        r["observed"] == "h10_nodoc-cpt_noground" for r in result
    )


def test_no_silent_fallback_for_missing_families():
    run1 = report.Run("x", pairs("ehrsql", ["h10", "d1"], ""))
    with pytest.raises(ValueError, match="Missing answerable"):
        run1.blocks("ehrsql", {"1": (1, 0)})
    with pytest.raises(ValueError, match="Inconsistent"):
        report.Run("x", [*pairs("eicu", ["a"]), *pairs("eicu", ["b"], "other")])


def test_publish_uses_source_positions_and_preserves_old_journal(tmp_path, monkeypatch):
    args = Namespace(
        out=tmp_path / "run",
        name="audit",
        model=run.MODEL,
        scope="sample",
        datasets=["eicu"],
        configs=["h10_nodoc", "repair", "cpt_noval"],
        protocol="docs/decisoes.md",
    )
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "population", lambda *args: [(47, None)])
    monkeypatch.setattr(families, "families", lambda _: {47: "group"})
    (tmp_path / "outcomes").mkdir()
    (tmp_path / "runs.csv").write_text(
        "run,date,model,scope,configs,calls,usd,sqlite,protocol\n"
    )
    cfg = run.config(args)
    assert all(
        set(item)
        == {"values", "output_rules", "spelling", "descriptions", "retrieval", "repair"}
        for item in cfg["configs"].values()
    )
    with journal(args.out) as log:
        log.freeze("config", "run", cfg)
        for name in args.configs:
            key = f"eicu/47/{name}"
            log.put("prediction", key, dict(status="executed", sql=name, signal="ok"))
            log.put(
                "score",
                key,
                dict(
                    answerable=True, correct=True, refused=False, status="correct_sql"
                ),
            )
    run.publish(args)
    saved = report.read(tmp_path / "outcomes/audit.csv")
    assert len(saved) == 3 and all(
        r["question"] == "48" and r["family"] == "group" for r in saved
    )


def test_incomplete_and_unsealed_runs_refused(tmp_path):
    with pytest.raises(ValueError, match="incomplete"):
        frozen.verify(tmp_path, tmp_path)
    (tmp_path / "summary.json").write_text("{}")
    with sqlite3.connect(tmp_path / "journal.sqlite") as db:
        db.execute("CREATE TABLE events (kind,key,context,payload,digest)")
    with pytest.raises(subprocess.CalledProcessError):
        frozen.verify(tmp_path, tmp_path)


def test_frozen_populations_and_identity(tmp_path, monkeypatch):
    positions = dict.fromkeys(report.DATASETS, [0])
    audit = dict(identity="id", rule="hash", priority=dict.fromkeys(positions, ["d1"]))

    def store(name, **kw):
        record = dict(
            journal="id",
            rule="hash",
            dataset=name,
            rows=[dict(winner="d1", votes=1, valid=1)],
        )
        (tmp_path / f"{name}.json").write_text(json.dumps(record | kw))

        path = tmp_path / f"{name}.json"
        monkeypatch.setitem(
            frozen.VOTE_HASHES, name, sha256(path.read_bytes()).hexdigest()
        )

    for d in report.VOTE_HEALTH:
        store(d)
    with pytest.raises(ValueError, match="Missing frozen"):
        frozen.load_votes(tmp_path, audit, positions)
    store("spider")
    assert len(frozen.load_votes(tmp_path, audit, positions)) == 3
    (tmp_path / "spider.json").write_text("{}")
    with pytest.raises(ValueError, match="Changed frozen choices"):
        frozen.load_votes(tmp_path, audit, positions)
    for override in [
        dict(journal="other"),
        dict(rule="other"),
        dict(dataset="other"),
        dict(rows=[]),
        dict(rows=[dict(winner="other", votes=1, valid=1)]),
    ]:
        store("spider", **override)
        with pytest.raises(ValueError, match="Invalid frozen"):
            frozen.load_votes(tmp_path, audit, positions)


def test_preview_cannot_overwrite_local_edits(tmp_path):
    from ablation.panel_sync import publish

    path = tmp_path / "preview.html"
    publish(path, b"v1", check=False)
    publish(path, b"v2", check=False)
    publish(path, b"v2", check=True)
    path.write_text("notes")
    with pytest.raises(ValueError, match="local edits"):
        publish(path, b"v3", check=False)
    assert path.read_text() == "notes"


@pytest.mark.parametrize("loss,decision", [(1, "fica"), (2, "sai")])
def test_vote_refusal_limit_is_inclusive_and_only_mimic_iii(loss, decision):
    rows = []
    for dataset in report.VOTE_HEALTH:
        for row in pairs(dataset, ["vote", "h10_nodoc"]):
            row["correct"] = str(int(row["config"] == "vote"))
            rows.append(row)
            if dataset == "mimic_iii":
                for q in range(100):
                    rows.append(
                        dict(
                            row,
                            question=str(q + 2),
                            answerable="0",
                            family="",
                            correct=str(int(row["config"] != "vote" or q >= loss)),
                        )
                    )
    means = list(report.effects([report.Run("full", rows)], DEFS))
    assert len(means) == 1 and means[0]["vote_decision"] == decision


def test_p91_refuses_stale_parts_and_republication(tmp_path, monkeypatch):
    from ablation import p91
    from types import SimpleNamespace

    tests = tmp_path / "parts"
    results = tmp_path / "public"
    (results / "outcomes").mkdir(parents=True)
    monkeypatch.setattr(report, "RESULTS", results)
    monkeypatch.setattr(p91.datasets, "NAMES", ("bird", "spider"))
    monkeypatch.setattr(p91.datasets, "load", lambda *args: [object()])
    monkeypatch.setattr(
        p91, "export", lambda log, name, *args: [dict(dataset=name, question="1")]
    )
    args = SimpleNamespace(part=tests, datasets=["bird"], source=None, db=None)
    positions = dict(bird=[0], spider=[0])
    p91.publish(args, None, positions, {}, dict(identity="one"))
    args.datasets = ["spider"]
    with pytest.raises(ValueError, match="Stale"):
        p91.publish(args, None, positions, {}, dict(identity="two"))
    target = results / "outcomes/full.csv"
    assert not target.exists()
    p91.publish(args, None, positions, {}, dict(identity="one"))
    assert len(report.read(target)) == 2
    with pytest.raises(ValueError, match="already published"):
        p91.publish(args, None, positions, {}, dict(identity="one"))


def test_panel_keeps_zeroes_and_denominators():
    html = (report.ROOT / "docs/painel-agente.html").read_text()

    def data(key):
        raw = html.split(f"const {key}=", 1)[1]
        return json.JSONDecoder().raw_decode(raw)[0]

    pairs = data("pairs")
    assert pairs["RQ1 d1 c3 all"]["sihrd9"] == [0, 0, 100]
    assert pairs["RQ1 b a all"]["ehrsql"] == [11, 4, 80, 0, 2]
    assert data("explored")["h15"]["sihrd9"] == ["h14", 0, 0, 100]
    assert all(
        len(v) in (3, 5) and v[2] > 0
        for row in pairs.values()
        for v in row.values()
        if isinstance(v, list)
    )
