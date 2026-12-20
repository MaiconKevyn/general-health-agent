from collections import Counter
from pathlib import Path

import pytest

from research.d1_recheck import shape
from research.d1_recheck_tables import CHECK, STUDY, read, key, summarize, transition

PAPER = (Path(__file__).resolve().parents[1] / "paper/main.tex").read_text()


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([], "empty"),
        ([(None,), (None,)], "null_only"),
        ([(0,)], "scalar_zero"),
        ([("0",)], "other"),
        ([(0,), (0,)], "other"),
        ([(None, 0)], "other"),
    ],
)
def test_result_shape(rows, expected):
    assert shape(rows) == expected


def test_repeated_contrasts():
    old = read(STUDY / "outcomes.csv")
    new = read(CHECK / "reproduced/outcomes.csv")
    assert len(old) == len(new) == 3578
    for first, second in zip(old, new, strict=True):
        assert key(first) == key(second)
        assert first["c3"] == first["d1"] == second["c3"] == second["d1"]
        for variant in ("case_c3", "case_d1"):
            assert (first[variant] == "correct_sql") == (
                second[variant] == "correct_sql"
            )
    assert summarize(CHECK) == (CHECK / "fields.csv").read_bytes()
    for study in (STUDY, CHECK / "reproduced"):
        pairs = read(study / "paired.csv")
        changes = {
            (r["dataset"], r["mode"]): (int(r["gained"]), int(r["lost"]))
            for r in pairs
            if (r["before"], r["after"], r["subset"]) == ("c3", "d1", "answerable")
        }
        assert changes == {
            ("eicu", "published"): (0, 0),
            ("mimic_iii", "published"): (0, 0),
            ("eicu", "preserve"): (33, 0),
            ("mimic_iii", "preserve"): (74, 0),
        }
    assert "33 and 74 gains with no losses" in PAPER


def test_replay_matches_gains_and_explains_misses():
    cases = read(CHECK / "edits.csv")
    original = {key(r): r for r in read(STUDY / "outcomes.csv")}
    assert len(cases) == 184 and sum(int(r["edits"]) for r in cases) == 196
    active = [r for r in cases if r["masked"] == "0" and r["answerable"] == "1"]
    assert len(active) == 159
    shapes = Counter()
    counts = Counter()
    for row in active:
        prior = original[key(row)]
        pair = transition(row["before"], row["after"])
        assert pair == transition(prior["case_c3"], prior["case_d1"])
        counts[pair] += 1
        if pair == "gained":
            shapes[row["before_shape"]] += 1
    assert counts == {"kept": 6, "still_wrong": 46, "gained": 107}
    assert shapes == {"empty": 34, "null_only": 46, "scalar_zero": 27}
    assert (
        f"{shapes['null_only']} returned only nulls, {shapes['empty']} returned no rows and {shapes['scalar_zero']} returned a scalar zero"
        in PAPER
    )
    fields = {r["fields"]: int(r["gained"]) for r in read(CHECK / "fields.csv")}
    assert f"{fields['lab.labname']} involved lab names" in PAPER
    assert f"{fields['d_items.label']} of 74 involved" in PAPER
