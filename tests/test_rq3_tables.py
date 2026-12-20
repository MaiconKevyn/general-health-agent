"""Check the schema weights, reproducibility and RQ3 text against the release."""

import csv
from unittest.mock import Mock

import pytest

from research.rq3_tables import ROOT, STUDY, draw, estimates, tables


def test_shared_draw_and_fixed_schema_weights():
    # Duplicate the smaller family in the first schema, halving its sample size.
    a, b, c = (1, 1, 1, 0), (4, 1, 2, 1), (1, 0, 3, 2)
    rng = Mock()
    rng.choices.side_effect = [[a, a], [c]]
    stats = draw([(8, [a, b]), (4, [c])], rng)
    assert rng.choices.call_count == 2
    assert stats == pytest.approx(estimates((5, 4, 7, 2)))
    assert stats[2] == pytest.approx(200 / 7 - 80)
    assert stats[3] == pytest.approx(400 / 6)


def test_published_rq3():
    for name, data in tables().items():
        assert (STUDY / name).read_bytes() == data
    tex = (ROOT / "paper/main.tex").read_text()
    discussion = tex.split(r"\section{Failure analysis and discussion}")[1]
    with (STUDY / "counts.csv").open() as source:
        rows = list(csv.DictReader(source))
    assert [r["dataset"] for r in rows] == ["mimic_iv", "eicu", "mimic_iii"]
    assert [int(r["families"]) for r in rows] == [125, 146, 144]
    for row in rows:
        dr, dl = int(row["strict_repeated"]), int(row["strict_later"])
        assert rf"{dr}/{dr + dl} ({100 * dr / (dr + dl):.2f}\%)" in discussion
    assert r"Later nonmatch (19.05\%)" in tex
    assert r"Repeated match (80.95\%)" in tex
    with (STUDY / "intervals.csv").open() as source:
        for row in csv.DictReader(source):
            low, high = float(row["low"]), float(row["high"])
            point = float(row["estimate"])
            if row["metric"].endswith("_pp"):
                assert f"{point:.2f} points ({low:.2f} to {high:.2f})" in discussion
            else:
                assert rf"{point:.2f}\%" in discussion
                interval = rf"{low:.2f}--{high:.2f}\%"
                assert interval in discussion
                if row["metric"] == "missed_pct":
                    assert interval in tex.split(r"\end{abstract}")[0]
