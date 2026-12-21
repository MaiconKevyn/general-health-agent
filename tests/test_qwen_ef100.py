"""Verify the complete paired sample independently of private runs."""

from collections import Counter
from hashlib import sha256
import json

from research import qwen_ef_tables as tables


def test_published_sample():
    data = tables.verify()
    assert len(data["matrix"]) == 60
    assert len(data["contrasts"]) == 14
    assert data["usage"][-1]["calls"] == 1100
    assert data["usage"][-1]["truncated"] == 6
    for row in data["matrix"]:
        assert row["n"] == (100 if row["level"] == "total" else 25)
        assert (
            sum(row[k] for k in ("both", "only_qwen", "only_luna", "neither"))
            == row["n"]
        )
    for row in data["metrics"]:
        assert row["n"] == row["executed"] + row["abstained"] + row["failed"]
        assert row["accepted"] == row["exact"] + row["superset"] + row["series"]
    totals = {
        r["arm"]: (float(r["qwen_ex"]), float(r["luna_ex"]))
        for r in data["matrix"]
        if r["level"] == "total"
    }
    assert totals["d1"] == (35, 51)
    assert totals["e4"] == (35, 56)
    assert totals["f6"] == (29, 80)
    assert [
        (r["arm"], r["control"]) for r in data["contrasts"] if float(r["p_holm"]) < 0.05
    ] == [("f5", "d1")]


def test_prefix_rescoring_and_integrity():
    study = tables.STUDY
    assert (study / "outcomes.sha256").read_text().strip() == sha256(
        (study / "outcomes.csv").read_bytes()
    ).hexdigest()
    receipt = json.loads((study / "receipt.json").read_text())
    assert set(receipt["predictions"]) == set(tables.ARMS)
    current = tables.read_csv(study / "outcomes.csv")
    assert Counter(row["arm"] for row in current) == dict.fromkeys(tables.ARMS, 100)
    index = {(row["pair"], row["arm"]): row for row in current}
    prefix = tables.read_csv(study.with_name("2026-12-21-qwen-ef-50") / "outcomes.csv")
    changes = []
    for old in prefix:
        new = index[old["pair"], old["arm"]]
        assert old | {"status": new["status"]} == new
        if old["status"] != new["status"]:
            changes.append((old["arm"], old["status"], new["status"]))
    assert changes == [("e2", "timeout", "mismatch")]
