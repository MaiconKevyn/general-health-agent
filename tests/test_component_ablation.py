"""Audit the public single-pass component ledger without invoking the runner."""

from collections import Counter
import json

import pytest

from research import component_ablation as c


def test_public_ledger_is_reproducible():
    for filename, expected in c.build().items():
        assert (c.STUDY / filename).read_bytes() == expected


def test_effects_and_coverage():
    matrix = c.rows(c.STUDY / "matrix.csv")
    index = {(r["arm"], r["control"], r["dataset"]): r for r in matrix}
    assert len(index) == len(matrix)
    registered = [r for r in matrix if r["family"] == "v2"]
    assert len(registered) == 78
    panel = c.overview(registered).decode()
    assert panel.count("| RQ") == 17 + 2  # Include both table headers.
    assert panel.count("**Pendente**") == 11 + 1  # Include the legend.
    assert Counter(r["rq"] for r in registered if r["status"] == "disponivel") == {
        "RQ1": 18,
        "RQ2": 7,
        "RQ3": 18,
        "RQ4": 15,
        "RQ5": 9,
    }
    assert {k for k, r in index.items() if r["status"] != "disponivel"} == set(c.GAPS)
    for (arm, _control, dataset), r in index.items():
        n = int(r["answerable"])
        assert n == c.EXPECTED[dataset] == 100 - int(r["unanswerable"])
        if r["status"] != "disponivel":
            assert all(not r[k] for k in list(r)[9:-2])
            continue
        diff = int(r["hits"]) - int(r["control_hits"])
        assert diff == int(r["gains"]) - int(r["losses"])
        assert float(r["delta_pp"]) == pytest.approx(100 * diff / n, abs=0.000051)
        if n < 100:
            assert int(r["refused"]) - int(r["control_refused"]) == int(
                r["refusal_gains"]
            ) - int(r["refusal_losses"])
        else:
            assert not r["refused"]
        if arm == "d1":
            assert r["observed_control"] == (
                "c3r" if dataset in ("ehrsql", "bird", "spider") else "c3"
            )
        if dataset not in c.sources.DOCS:
            assert r["observed_control"] not in ("h10_nodoc", "h14_nodoc")
    for old in c.rows(c.sources.STUDY / "questions.csv"):
        r = index[old["arm"], old["control"], old["dataset"]]
        assert r["answerable"] == old["n"]
        assert all((r[k] or "0") == old[k] for k in old if k != "n")


def test_interactions():
    effects = c.rows(c.STUDY / "interactions.csv")
    assert len(effects) == 8
    for r in effects:
        delta = sum(
            int(r[k]) * s
            for k, s in (
                ("both", 1),
                ("first_only", -1),
                ("second_only", -1),
                ("neither", 1),
            )
        )
        assert float(r["interaction_pp"]) == pytest.approx(
            100 * delta / int(r["n"]), abs=0.000051
        )
        if r["dataset"] == "sihrd9":
            assert r["component_pair"] == "documentacao_revisao" and delta == 7


@pytest.mark.parametrize(
    "bad", [{"model": "qwen", "rep": 1}, {"model": "gpt-6-luna", "rep": 2}]
)
def test_reject_foreign_run(tmp_path, monkeypatch, bad):
    monkeypatch.setattr(c.sources, "STUDY", tmp_path)
    (tmp_path / "receipts.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="model or repetition"):
        c.sample()


def test_sihrd9_provenance_and_coverage():
    outcomes = c.rows(c.STUDY / "sihrd9.csv")
    assert len(outcomes) == 100
    assert Counter(r["validation"] for r in outcomes) == {
        "skipped": 72,
        "unchanged": 28,
    }
    assert sum(int(r["candidates"]) for r in outcomes) == 23
    for key, value in [
        ("pair", "2"),
        ("c3", "foreign"),
        ("a", ""),
        ("validation", "changed"),
    ]:
        with pytest.raises(ValueError, match="drift"):
            c.merge_sihrd9([outcomes[0].copy()], [dict(outcomes[0], **{key: value})])


def test_rq1_diagnostics():
    from research import rq1_tables

    totals = list(rq1_tables.diagnostics(c.sample()))
    assert c.csv_bytes(totals) == (c.STUDY / "rq1.csv").read_bytes()
    assert len(totals) == 27
    for t in totals:
        assert t["executed"] + t["failed"] + t["missed"] == t["n"]
        assert t["hits"] <= t["executed"]
        if t["dataset"] == "sihrd9":
            assert t["strict"] <= t["hits"]


def test_duckdb_inputs_respect_evidence_mask():
    from research.rq1_sihrd9 import request

    job = dict(
        question="Total?", evidence={"candidates": ["one"]}, gold_sql="hidden", id=42
    )
    a, b = [request("DDL", job, k) for k in ("a", "b")]
    assert "DuckDB" in a["messages"][0]["content"]
    assert a["messages"][0] == b["messages"][0]
    payload = json.loads(a["messages"][1]["content"])
    assert payload == {"schema": "DDL", "question": "Total?"}
    assert json.loads(b["messages"][1]["content"]) == dict(
        payload, evidence=job["evidence"]
    )
    assert request("DDL", dict(job, evidence=None), "b") == a
