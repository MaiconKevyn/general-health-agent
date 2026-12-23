"""Check information boundaries and fallback behavior without calling a provider."""

import json
import pytest

from ablation import reconstruct as study
from healthbench.components import reconstruction as component

CTX = dict(
    question="How many distinct visits?",
    dialect="SQLite",
    clock=None,
    A={"sql": "SELECT x FROM t"},
    B={"sql": "SELECT COUNT(x) FROM t"},
)
NEW = "SELECT COUNT(DISTINCT x) FROM t"


def test_only_aggregate_visibility_changes():
    declared = component.schema(
        {"t": ["x", "y"], "unused": ["id"]}, [CTX[s]["sql"] for s in "AB"], "sqlite"
    )
    assert declared == {"t": ["x", "y"]}
    obs = {"counts": ["5-10"]}
    control, active = [
        component.proposal(
            study.MODEL, CTX, declared, {"tool": "inspect_grain"}, obs, arm
        )
        for arm in (study.CONTROL, study.ACTIVE)
    ]
    assert control["store"] is False
    a, b = [json.loads(req["messages"][1].pop("content")) for req in (control, active)]
    assert control == active
    assert a == dict(CTX, declared=declared, plan={"tool": "inspect_grain"})
    assert b == dict(a, observation=obs)


def check(**updates):
    fields = dict(
        action="reconstruct",
        issue="grain",
        quote="distinct visits",
        defects="both count rows",
        evidence="distinct units requested",
        change="count distinct",
        sql=NEW,
    )
    return component.screen(CTX, dict(fields, **updates), lambda sql: sql)


def test_supported_proposal_still_requires_execution():
    assert check() == ("candidate", NEW)
    assert component.screen(CTX, None, str) == ("invalid", None)


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (dict(action="keep"), "keep"),
        (dict(quote="wrong"), "uncited"),
        (dict(evidence="  "), "uncited"),
        (dict(issue="none"), "uncited"),
        (dict(sql="select X from T -- formatting"), "duplicate"),
        (dict(sql="select count(x) from t"), "duplicate"),
        (dict(sql="SELECT 1; DROP TABLE t"), "invalid_sql"),
        (dict(sql="DELETE FROM t"), "invalid_sql"),
        (dict(sql="SELECT * INTO tmp FROM t"), "invalid_sql"),
    ],
)
def test_retain_previous_decision(change, reason):
    assert check(**change) == (reason, None)


def test_execution_precedes_comparison_and_same_sql_is_reused(tmp_path, monkeypatch):
    from ablation import reconstruction_review as review
    from ablation.journal import journal

    calls = []
    with journal(tmp_path) as log:

        def execute(case, sql, duck):
            calls.append(sql)
            if sql == "bad":
                raise ValueError
            return []

        def assess(case, rows, judge):
            assert rows == [] and log.count("decision") == 1
            return "wrong_result"

        monkeypatch.setattr(review, "run_candidate", execute)
        monkeypatch.setattr(review, "assess", assess)

        def evaluate(sql):
            return review.evaluate(log, "d/1", None, sql, None, None, False)[1]

        assert evaluate(NEW) == evaluate(NEW) == "wrong_result"
        assert evaluate("bad") == evaluate("bad") == "sql_error"
        assert calls == [NEW, "bad"]
        assert sorted(dict(log.all("decision")).values()) == [
            "apply",
            "execution_error",
        ]


def test_failed_reference_halts_and_cannot_revoke_new_answer(tmp_path, monkeypatch):
    from ablation import reconstruction_review as review
    from ablation.journal import journal

    monkeypatch.setattr(review, "run_candidate", lambda *a: [])

    def fail(*args):
        raise ValueError("reference")

    monkeypatch.setattr(review, "assess", fail)
    with journal(tmp_path) as log:
        with pytest.raises(ValueError, match="reference"):
            review.evaluate(log, "d/1", None, NEW, None, None, False)
        assert list(dict(log.all("decision")).values()) == ["apply"]
        assert log.count("score") == 0


def test_reconstruction_uses_fixed_baselines_and_all_600_positions():
    from decimal import Decimal
    from ablation import report
    from ablation.reconstruction_review import ARMS, BASE

    runs = {r.name: r for r in report.load()}
    new, old = runs["reconstruction"], runs["investigation"]
    coverage = report.read(report.RESULTS / "reconstruction/coverage.csv")
    assert len(coverage) == 12 and sum(map(len, new.cells.values())) == 2400
    for item in coverage:
        d, arm = item["dataset"], item["arm"]
        assert arm in ARMS
        for source in (BASE, "d1"):
            assert new.cells[d, source] == old.cells[d, source]
        _, _, ex, refusals = new.pair(d, arm, BASE)
        assert len(ex) + len(refusals) == 100
        assert all(a == b for a, b in refusals.values())
        stats = report.tally(ex)
        for k in ("gains", "losses"):
            assert stats[k] == int(item[k])
        assert sum(
            int(item[k])
            for k in "keep invalid uncited invalid_sql duplicate execution_error apply".split()
        ) == int(item["eligible"])
        assert int(item["rescued_double"]) == sum(
            a == 1
            and b == 0
            and old.cells[d, study.review.BASE][q]["correct"]
            == old.cells[d, "d1"][q]["correct"]
            == "0"
            for q, (a, b) in ex.items()
        )
    usage = report.read(report.RESULTS / "reconstruction/usage.csv")
    meta = next(
        row
        for row in report.read(report.RESULTS / "runs.csv")
        if row["run"] == "reconstruction"
    )
    assert sum(int(row["calls"]) for row in usage) == int(meta["calls"]) == 178
    assert (
        sum(Decimal(row["usd"]) for row in usage)
        == Decimal(meta["usd"])
        <= Decimal("0.25")
    )
