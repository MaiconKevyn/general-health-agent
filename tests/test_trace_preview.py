"""Validate the offline mockups against the pinned public development tables."""

from pathlib import Path
import json

from research.component_ablation import STUDY, V2, rows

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


def test_preview_cases_use_only_paired_public_fields():
    def by_key(path, arm=None):
        return {
            (row["dataset"], int(row["pair"])): row
            for row in rows(path / "paired.csv")
            if not arm or row["arm"] == arm
        }

    draft = by_key(BASE / "experiments/2026-12-21-h10")
    review = by_key(BASE / "experiments/2026-12-21-h14")
    without = by_key(V2 / "luna-sample", "h14_nodoc")
    examples = embedded("cases")
    assert len(examples) == 8
    assert len({x["d"] for x in examples}) == 6
    for item in examples:
        key = item["d"], item["id"]
        first, second = draft[key], review[key]
        limited = without[key] if key[0] in {"bird", "spider", "sihrd9"} else second
        assert item == dict(
            d=key[0],
            id=key[1],
            draft=first["status"],
            final=second["status"],
            sources=[
                int(first[k])
                for k in ("declared", "observed", "inferred", "documented")
            ],
            route=second["route"],
            decision=second["decision"],
            source=second["source"],
            ts=[float(r["elapsed_s"]) for r in (first, second)],
            tokens=[int(r["input"]) + int(r["output"]) for r in (first, second)],
            nodoc=limited["status"],
            nd=limited["decision"],
        )
