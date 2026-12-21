"""Check the SIHRD9 development prefix without the private prompts or databases."""

from collections import Counter
from hashlib import sha256
import json

from research import qwen_ef_tables as tables

STUDY = tables.STUDY.with_name("2026-12-21-qwen-ef-50")


def test_prefix_tables():
    derived = tables.verify(STUDY)
    assert derived["usage"][-1]["calls"] == 550
    assert len(derived["contrasts"]) == 14
    sizes = dict(zip(tables.LEVELS, (13, 13, 12, 12), strict=True), total=50)
    assert Counter(v["level"] for v in derived["matrix"]) == dict.fromkeys(sizes, 12)
    for row in derived["matrix"]:
        assert row["n"] == sizes[row["level"]]
        assert (
            sum(row[key] for key in ("both", "only_qwen", "only_luna", "neither"))
            == row["n"]
        )
    for row in derived["metrics"]:
        assert row["n"] == row["executed"] + row["abstained"] + row["failed"]
        assert row["accepted"] == row["exact"] + row["superset"] + row["series"]
    d1, luna = derived["metrics"][:2]
    assert (d1["accepted"], luna["accepted"]) == (15, 19)


def test_prefix_positions_and_receipt():
    rows = tables.read_csv(STUDY / "outcomes.csv")
    receipt = json.loads((STUDY / "receipt.json").read_text())
    assert set(receipt["predictions"]) == set(tables.ARMS)
    assert (STUDY / "outcomes.sha256").read_text().strip() == sha256(
        (STUDY / "outcomes.csv").read_bytes()
    ).hexdigest()
    d1, _ = tables.controls()
    expected = tables.selected(d1, 100)[:50]
    assert Counter(int(r["pair"]) for r in rows) == dict.fromkeys(expected, 11)
