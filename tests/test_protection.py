"""A single blinded proposal must not silently change unrelated restrictions."""

import pytest
from ablation import protect as study
from healthbench.components import detection, protection as guard
from healthbench.correction.config import POLICIES

SQL = "SELECT COUNT(*) FROM orders WHERE year = 2025"
PATCH = "SELECT COUNT(DISTINCT buyer) FROM orders WHERE year = 2025"
QUOTE = "distinct buyers"


def context():
    fields = dict.fromkeys(detection.SLOTS, "")
    fields.update(
        operation="count",
        support="clear",
        grain="distinct_entities",
        quote=QUOTE,
        unit="orders.buyer",
    )
    return dict(
        question="How many distinct buyers in 2025?",
        dialect="SQLite",
        declared={"orders": ["buyer", "year", "price"]},
        requirements=fields,
        current={"sql": SQL},
        alternative={"sql": SQL},
    )


def answer(**changes):
    value = dict(
        sql=PATCH,
        action="patch",
        issue="grain",
        quote=QUOTE,
        defect="duplicates",
        evidence="repeated key",
        change="distinct count",
    )
    return dict(value, **changes)


def test_grain_requires_repetition_and_unchanged_scope():
    for before, sql, expected in [
        ({}, PATCH, "unverified"),
        ({"repeat": 3}, PATCH, "apply"),
        ({"repeat": 3}, PATCH.replace("2025", "2024"), "scope"),
        ({"repeat": 3}, PATCH.replace("buyer", "price"), "scope"),
        ({"repeat": 3}, PATCH + " LIMIT 2", "scope"),
    ]:
        assert (
            guard.gate(context(), answer(sql=sql), SQL, sql, before, {}, False, True)
            == expected
        )
    assert (
        guard.gate(context(), answer(), SQL, PATCH, {"repeat": 3}, {}, False, False)
        == "no_effect"
    )


def test_predicate_must_be_anchored_and_preserve_old_conditions():
    ctx = context()
    ctx["requirements"].update(filters="orders.year", grain="rows")
    old = "SELECT COUNT(*) FROM orders WHERE price > 5"
    a = answer(quote="in 2025", issue="filter")
    assert (
        guard.gate(ctx, a, old, old + " AND year = 2025", {}, {}, False, True)
        == "apply"
    )
    for sql in (SQL, old + " AND year = 2024", old + " OR year = 2025"):
        assert guard.gate(ctx, a, old, sql, {}, {}, False, True) == "scope"


def test_unsupported_changes_and_citations_do_not_pass():
    ctx = context()
    ctx["requirements"].update(support="ambiguous")
    assert (
        guard.gate(ctx, answer(), SQL, PATCH, {"repeat": 3}, {}, False, True)
        == "uncertain"
    )
    assert (
        guard.gate(context(), answer(quote="invented"), SQL, PATCH, {}, {}, False, True)
        == "uncited"
    )
    assert (
        guard.gate(
            context(), answer(), SQL, PATCH, {"repeat": 3}, {"empty": 1}, False, True
        )
        == "new_conflict"
    )


def test_new_select_still_requires_execution():
    assert guard.candidate(context(), answer(quote=""), str) == ("execute", PATCH)
    assert guard.candidate(context(), answer(sql=SQL.lower()), str) == (
        "duplicate",
        None,
    )
    for sql in (
        "DELETE FROM orders",
        SQL + "; SELECT 2",
        "SELECT * INTO tmp FROM orders",
    ):
        assert guard.candidate(context(), answer(sql=sql), str) == (
            "unsafe_or_invalid",
            None,
        )


def test_arms_and_seal(tmp_path):
    a, b, c = [
        POLICIES[k] for k in (study.STRUCTURAL, study.PERMISSIVE, study.PROTECTED)
    ]
    assert a[0] != c[0] == b[0] and a[1] and c[1] and not b[1]
    with study.journal(tmp_path) as log:
        with pytest.raises(ValueError, match="Incomplete"):
            study.verify_calls(log, {})
        log.put("intent", "uncertain", 1)
        with pytest.raises(ValueError, match="Unresolved"):
            study.verify_calls(log, {}, False)
