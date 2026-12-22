"""Checks on published transitions, without private artifacts or provider calls."""

from collections import Counter
import pytest

from research import h20_audit as audit
from research.h20_replay import substitute


def test_stage_per_question_uses_furthest_option():
    counts = Counter()
    for result, expected in (
        ("out_of_scope", "grammar"),
        ("unsupported", "unsupported"),
        ("indistinct", "indistinct"),
        ("weak", "review"),
    ):
        counts[result] += 1
        assert audit.stage(counts) == expected
    assert audit.stage(Counter()) == "none"


def test_replay_replaces_only_candidate_spans():
    job = dict(dialect="SQLite", draft="SELECT a FROM items WHERE a > 10 AND a < 12")
    option = dict(current="items.a", alternative="items.b", spans=[[26, 27], [37, 38]])
    assert substitute(job, option) == 'SELECT a FROM items WHERE "b" > 10 AND "b" < 12'
    with pytest.raises(ValueError):
        substitute(job, dict(option, alternative="other.b"))
    with pytest.raises(ValueError):
        substitute(job, dict(option, spans=[[26, 27], [26, 27]]))


def test_public_reconstruction_and_coverage():
    audit.verify()
    data = audit.merge(audit.STUDY)
    wrong = [r for r in data if not r["hit"]]
    assert len(wrong) == 183
    assert sum(r["origin"] == "inherited" for r in wrong) == 75
    assert Counter(r["stage"] for r in wrong) == dict(
        none=124, grammar=13, unsupported=24, indistinct=6, review=16
    )
    assert sum(r["options"] for r in data) == 250
    assert sum(r["reviewed"] for r in data) == 55
    assert all(r["cue_flip"] <= r["review_flip"] <= r["flip"] for r in data)
    assert {r["dataset"] for r in wrong if r["flip"]} == {"sihrd9"}
    assert [
        sum(r[k] for r in wrong)
        for k in ("flip", "review_flip", "cue_flip", "proposed_flip")
    ] == [9, 2, 1, 0]
    assert [
        sum(r[k] for r in data if r["hit"])
        for k in ("flip", "review_flip", "cue_flip", "proposed_flip")
    ] == [56, 21, 6, 1]
    assert audit.summarize(wrong)["union_flip"] == 31
    assert audit.summarize(wrong)["any_flip"] == 40


def test_duplicate_pair_and_mismatched_trial(tmp_path):
    with pytest.raises(ValueError, match="Duplicate"):
        audit.index([dict(dataset="db", pair="1")] * 2)
    for f in audit.FILES:
        (tmp_path / f).write_bytes((audit.STUDY / f).read_bytes())
    p = tmp_path / "trials.csv"
    lines = p.read_text().splitlines()
    p.write_text("\n".join([lines[0], *lines[2:]]) + "\n")
    with pytest.raises(ValueError, match="Unpaired"):
        audit.merge(tmp_path)
