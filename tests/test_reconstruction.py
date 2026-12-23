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
