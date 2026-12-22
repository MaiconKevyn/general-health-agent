"""Public audit and negative cases for pair identity and score reuse."""

import pytest

from research import h20_tables as study


def test_receipts_and_control_counts():
    study.verify()
    rows = study.prior.history.rows(study.STUDY / "metrics.csv")
    counts = {(r["dataset"], r["arm"]): int(r["accepted"]) for r in rows}
    assert counts["health", "h14_nodoc"] == 202
    assert counts["health", "h14"] == 219
    assert counts["total", "h14"] == 353
    assert counts["total", "h14_nodoc"] == 331


def test_detect_pair_swap_and_changed_replays():
    rows = study.prior.history.rows(study.STUDY / "paired.csv")
    rows[0], rows[1] = rows[1], rows[0]
    with pytest.raises(ValueError, match="Misaligned"):
        study.summarize(rows)
    rows[0], rows[1] = rows[1], rows[0]
    next(r for r in rows if r["changed"] == "0")["status"] = "tampered"
    with pytest.raises(ValueError, match="Inconsistent"):
        study.summarize(rows)
