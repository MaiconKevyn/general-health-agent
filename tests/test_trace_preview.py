"""Validate the offline mockups against the pinned public development tables."""

from pathlib import Path
import json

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
    assert HTML.count('status: "done"') == 2
    assert HTML.count('status: "next"') == 1
    assert HTML.count('status: "pending"') == 4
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
