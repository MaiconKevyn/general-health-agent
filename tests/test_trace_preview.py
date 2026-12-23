"""Validate the offline mockups against the pinned public development tables."""

from pathlib import Path
import json

import pytest

from research import catalog_decision, panel_data, panel_sync
from research.component_ablation import STUDY, rows

BASE = Path(__file__).resolve().parents[1]
HTML = (BASE / "docs/painel-agente.html").read_text()


def embedded(name):
    data = HTML.split(f"const {name}=", 1)[1]
    return json.JSONDecoder().raw_decode(data)[0]


def test_preview_has_no_active_run_or_external_scripts():
    assert embedded("capture") is None
    assert "connect-src 'none'" in HTML
    assert "<script src" not in HTML
    assert "journal.sqlite" not in HTML
    assert "fetch(" not in HTML


def test_preview_cells_match_registered_contrasts():
    expected = {}
    for row in rows(STUDY / "matrix.csv"):
        if row["family"] != "v2":
            continue
        key = " ".join(row[k] for k in ("rq", "arm", "control", "scope"))
        value = row["status"]
        if value == "disponivel":
            value = [
                int(row[k])
                for k in (
                    "gains",
                    "losses",
                    "answerable",
                    "refusal_gains",
                    "refusal_losses",
                )
                if row[k]
            ]
        expected.setdefault(key, {})[row["dataset"]] = value
    assert len(expected) == 17
    assert list(embedded("pairs").items()) == list(expected.items())


def test_project_plan_and_decision_evidence():
    assert "const cases=" not in HTML and "tokens" not in HTML.lower()
    assert HTML.count('status: "done"') == 5
    assert HTML.count('status: "next"') == 1
    assert HTML.count('status: "pending"') == 1
    matrix = rows(STUDY / "matrix.csv")
    health = {"sihrd9", "ehrsql", "eicu", "mimic_iii"}
    comparisons = [
        r
        for r in matrix
        if r["dataset"] in health
        and r["arm"] == ("h14_nodoc" if r["dataset"] == "sihrd9" else "h14")
    ]
    # H.10 and H.14 agree on every paired EX and refusal outcome without documentation.
    review = [r for r in comparisons if r["control"] in ("h10", "h10_nodoc")]
    assert len(review) == 4
    assert all(
        int(r[k] or 0) == 0
        for r in review
        for k in ("gains", "losses", "refusal_gains", "refusal_losses")
    )
    refs = [r for r in comparisons if r["control"] == "h8"]
    assert len(refs) == 4
    for key, count in {
        "hits": 202,
        "control_hits": 198,
        "gains": 18,
        "losses": 14,
        "refused": 68,
        "control_refused": 64,
    }.items():
        assert sum(int(r[key] or 0) for r in refs) == count
    assert "202 de 314" in HTML and "18 ganhos e 14 perdas" in HTML


def test_direct_catalog_comparison():
    result = list(catalog_decision.compare(catalog_decision.sample()))
    assert catalog_decision.csv_bytes(result) == catalog_decision.REPORT.read_bytes()
    assert len(result) == 18
    group = [
        r
        for r in result
        if r["dataset"] in catalog_decision.HEALTH and r["arm"].startswith("h10")
    ]
    for ref, control, gains, losses, refused in (
        ("d1", 193, 24, 15, 67),
        ("h8", 198, 18, 14, 64),
    ):
        a = [r for r in group if r["control"] == ref]
        assert [
            sum(int(r[k] or 0) for r in a)
            for k in (
                "n",
                "hits",
                "control_hits",
                "gains",
                "losses",
                "refusals",
                "control_refusals",
            )
        ] == [314, 202, control, gains, losses, 68, refused]
    assert "17 contrastes e 4 controles" in HTML
    assert 'book: "Técnicas"' in HTML
    assert "location.reload()" in HTML


def test_sync_retains_local_capture_and_blocks_edits(tmp_path):
    f = tmp_path / "panel.html"
    state = tmp_path / "sync" / "last"
    local = HTML.replace("const capture=null;", 'const capture={"phase":"scoring"};')
    f.write_text(local)
    for patch in ("A", "B"):
        panel_sync.publish(HTML + patch, f, HTML, state)
        assert f.read_text() == local + patch
        panel_sync.publish(HTML + patch, f, HTML, state, check=True)
    f.write_text(local + "manual")
    with pytest.raises(ValueError, match="manual"):
        panel_sync.publish(HTML, f, HTML, state)
    assert f.read_text() == local + "manual"
    with pytest.raises(ValueError, match="non-public"):
        panel_sync.publish(local, f, HTML, state)


def test_rq1_dialog_and_pending_counts():
    by_key = {(r["dataset"], r["variant"]): r for r in rows(STUDY / "rq1.csv")}
    values = embedded("rq1Rows")
    labels = [
        "sihrd9",
        "ehrsql",
        "eicu",
        "mimic_iii",
        "health",
        "spider",
        "bird",
        "refused",
    ]
    for key, (_, n, *values_row) in zip(labels, values, strict=True):
        datasets = labels[:4] if key in ("health", "refused") else [key]
        status = "correct_refusals" if key == "refused" else "hits"
        total = sum(int(by_key[d, "a"]["n"]) for d in datasets)
        assert n == (100 * len(datasets) - total if key == "refused" else total)
        assert values_row == [
            sum(
                int(by_key.get((d, arm), by_key[d, "c3"])[status] or 0)
                for d in datasets
            )
            for arm in ("a", "b", "c3", "c3r", "d1")
        ]
    pairs = [x for group in embedded("pairs").values() for x in group.values()]
    assert len(pairs) == 78 and sum(isinstance(x, str) for x in pairs) == 11


def test_public_data_and_stable_navigation():
    assert panel_data.render(HTML) == HTML
    assert "topicIndex" not in HTML and "reading[i]" not in HTML
    assert HTML.count("github.com/MaiconKevyn/general-health-agent/blob/") == 1
    assert "blob/main/" in HTML and "let selected = 5," in HTML
    assert HTML.count("technique: ") == 7
    assert set(embedded("explored")) == set(panel_data.HISTORY)
    assert embedded("explored")["h21"]["bird"] == ["h14_nodoc", 5, 1, 100]
    for row in rows(STUDY / "catalog.csv"):
        if row["arm"].startswith("h10"):
            board = embedded("scoreboard")[row["dataset"]]
            assert board["h10"] == [
                int(row[k] or "0") for k in ("n", "hits", "unanswerable", "refusals")
            ]
            assert board[row["control"]] == [
                int(row[k] or "0")
                for k in ("n", "control_hits", "unanswerable", "control_refusals")
            ]
    with pytest.raises(ValueError, match="duplicate"):
        panel_data.render(HTML + "    const pairs={};")
