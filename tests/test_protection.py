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


def test_decision_is_locked_before_reference_and_replay_never_reexecutes(
    tmp_path, monkeypatch
):
    from types import SimpleNamespace
    from ablation import protection_review as review

    inputs = SimpleNamespace(cases={"x": None})
    records = []

    def run(*args):
        records.append(1)
        return [(1,)]

    monkeypatch.setattr(review.scoring, "run_candidate", run)
    monkeypatch.setattr(
        review, "effects", lambda *args: dict(state="candidate_check_failed")
    )
    with study.journal(tmp_path) as log:

        def score(*args):
            assert list(dict(log.all("decision")).values()) == [
                "candidate_check_failed"
            ]
            return "correct_sql"

        monkeypatch.setattr(review.scoring, "assess", score)
        args = (log, inputs, "x", context(), answer(), PATCH, None, None)
        result = review.evaluate(*args, False)
        assert result == review.evaluate(*args, True)
        assert len(records) == 1
        from ablation.protection_results import apply

        assert apply(result, False) and not apply(result, True)


def test_result_change_respects_duplicates_and_explicit_order():
    from ablation.protection_review import different

    a, b = [(1,), (2,)], [(2,), (1,)]
    assert not different(context(), SQL, PATCH, a, b)
    assert different(context(), SQL, PATCH + " ORDER BY 1", a, b)
    assert different(context(), SQL, PATCH, a, b + b)


def test_published_cohorts_preserve_the_same_v1_and_charge_the_union_once():
    from decimal import Decimal
    from ablation import report
    from ablation.protection_results import BASE

    trials = {r.name: r for r in report.load()}
    usage = report.read(report.RESULTS / "protection/usage.csv")
    registry = [
        r
        for r in report.read(report.RESULTS / "runs.csv")
        if r["run"] in ("protection-health", "protection")
    ]
    assert sum(int(r["truncated"]) for r in usage) == 0
    for table in (usage, registry):
        assert sum(int(r["calls"]) for r in table) == study.SIZE
        assert sum(Decimal(r["usd"]) for r in table) == Decimal("0.0498458")
    coverage = report.read(report.RESULTS / "protection/coverage.csv")
    history = trials["investigation"]
    for run, cohort, names, quota, switches, losses in (
        ("protection-health", "health", report.HEALTH, 70, 11, 1),
        ("protection", "all", report.DATASETS, 89, 15, 2),
    ):
        trial = trials[run]
        assert len(trial.cells) == 4 * len(names)
        for d in names:
            assert trial.cells[d, BASE] == history.cells[d, BASE]
            for q, old in history.cells[d, BASE].items():
                for arm in (study.STRUCTURAL, study.PROTECTED):
                    assert trial.cells[d, arm][q] == dict(old, config=arm)
                row = trial.cells[d, study.PERMISSIVE][q]
                assert row["refused"] == old["refused"]
                if old["answerable"] == "0":
                    assert row["status"] == old["status"]
        for arm in POLICIES:
            active = arm == study.PERMISSIVE
            data = [r for r in coverage if r["cohort"] == cohort and r["arm"] == arm]
            assert sum(int(r["eligible"]) for r in data) == quota
            assert sum(int(r["applied"]) for r in data) == (switches if active else 0)
            pairs = [
                pair for d in names for pair in trial.pair(d, arm, BASE)[2].values()
            ]
            assert (
                pairs.count((1, 0))
                == sum(int(r["rescued"]) for r in data)
                == (3 if active else 0)
            )
            assert pairs.count((0, 1)) == (losses if active else 0)
    impact = report.read(report.RESULTS / "protection/impact.csv")
    assert sum(int(r["n"]) for r in impact) == 15
    for change, n, correct in (("1", 3, "0"), ("-1", 2, "2")):
        changed = [r for r in impact if r["change"] == change]
        assert sum(int(r["n"]) for r in changed) == n
        assert all(
            r["route"] == "equal" and r["originals_correct"] == correct for r in changed
        )
