"""Public-only checks for H.21 outcome attribution and complete historical pairing."""

import pytest
from research import h21_tables as table


def test_vote_cannot_change_sql_or_score_by_itself():
    r = dict(
        dataset="mock",
        pair="1",
        d1="wrong_result",
        d1_cm="0.5",
        h14_nodoc="correct_sql",
        h14_nodoc_cm="1",
    )
    trace = dict(
        dataset="mock",
        pair="1",
        route="review",
        decision="switched",
        choice="B",
        a=table.BASE,
        issue="filter",
        selected="d1",
        status="wrong_result",
        cm="0.5",
    )
    table.validate(r, trace)
    assert r["h21"] == "wrong_result"
    for change in (
        dict(pair="2"),
        dict(choice="A"),
        dict(selected=table.BASE),
        dict(status="correct_sql"),
        dict(cm="1"),
        dict(decision="tie"),
        dict(route="equal"),
    ):
        with pytest.raises(ValueError):
            table.validate(r, dict(trace, **change))


def test_paired_results():
    table.verify()
    metrics = table.rows(table.STUDY / "metrics.csv")
    totals = {r["arm"]: r for r in metrics if r["dataset"] == "total"}
    assert len(totals) == 28
    for arm, hits in (("d1", 327), ("h14", 353), ("h14_nodoc", 331), ("h20", 331)):
        assert int(totals[arm]["accepted"]) == hits
    assert int(totals["h21"]["n"]) == 514
    assert totals["h21"]["refused"] == totals["h14_nodoc"]["refused"]
    for r in table.rows(table.STUDY / "contrasts.csv"):
        if r["dataset"] == "total":
            assert int(totals["h21"]["accepted"]) - int(
                totals[r["control"]]["accepted"]
            ) == int(r["gains"]) - int(r["losses"])
