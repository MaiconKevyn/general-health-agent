"""Blind requirement extraction and paired risk on unrelated synthetic schemas."""

import json
import sqlite3

import pytest

from ablation import detect as study
from healthbench.components import detection as m
from healthbench.adapters.sqlite import SQLite

QUESTION = "How many distinct buyers?"
NAMES = {"orders": ["buyer", "amount"]}
SQL = "SELECT COUNT(*) FROM orders"


def plan(**kwargs):
    answer = dict(
        support="clear",
        operation="count",
        grain="distinct_entities",
        quote="distinct buyers",
        **dict.fromkeys(m.SLOTS, ""),
    )
    answer["unit"] = "orders.buyer"
    return m.requirements(QUESTION, NAMES, dict(answer, **kwargs))


def test_prompt_has_no_access_to_either_candidate_or_evaluation():
    request = m.plan(study.MODEL, QUESTION, "SQLite", None, NAMES)
    assert request["store"] is False
    assert json.loads(request["messages"][1]["content"]) == dict(
        question=QUESTION, declared=NAMES, clock=None, dialect="SQLite"
    )
    assert plan(quote="wrong") is None
    bad = plan(filters="orders.buyer|orders.amount; DELETE FROM orders")
    assert bad["dropped"] == 1 and bad["filters"] == [("orders", "buyer")]


def test_identical_queries_can_hide_a_common_counting_error(tmp_path):
    path = tmp_path / "sales.db"
    db = sqlite3.connect(path)
    db.executescript(
        "CREATE TABLE orders(buyer,amount); INSERT INTO orders VALUES(1,12),(1,13),(2,17);"
    )
    db.close()
    flags, tasks = m.inspect(SQL, "sqlite", plan())
    sql, labels = m.probe(SQL, "sqlite", tasks)
    observed = m.evidence(labels, SQLite(path).execute(sql)[0])
    assert observed == {"repeat": 3} and "4096" in sql
    pair = [(flags, observed)] * 2
    assert m.risk(pair, study.ACTIVE)[0] == m.risk(pair, study.CONTROL)[0] + 3
    other, _ = m.inspect("SELECT COUNT(DISTINCT buyer) FROM orders", "sqlite", plan())
    assert m.risk([pair[0], (other, {})], study.ACTIVE)[0] == 0


@pytest.mark.parametrize("dialect", ["sqlite", "duckdb"])
def test_probe_keeps_scope_and_ignores_unbound_fields(dialect):
    sql = "SELECT SUM(s.total) FROM sales s WHERE s.total>10"
    query, labels = m.probe(
        sql, dialect, [("variation", ("sales", "region")), ("empty", None)]
    )
    assert labels == ["variation", "empty"]
    assert "WHERE s.total > 10" in query and '"s"."region"' in query
    assert m.evidence(labels, [0, 0, 0]) == {"empty": 1}
    assert m.evidence(labels, [5, 5, 3]) == {"variation": 2}
    assert m.probe(sql, dialect, [("repeat", ("other", "region"))]) is None


def test_no_unsupported_penalty_for_missing_source_and_no_observations_for_refusal():
    assert m.inspect(None, "sqlite", plan(support="missing")) == (
        {"abstention": 0},
        None,
    )
    assert m.inspect(None, "sqlite", plan()) == ({"abstention": 3}, None)
    assert m.inspect("delete from events", "sqlite", plan()) == (
        {"unsupported": 1},
        None,
    )


def test_incomplete_generation_cannot_be_scored(tmp_path):
    with study.journal(tmp_path) as log:
        with pytest.raises(ValueError, match="Incomplete"):
            study.verify_calls(log, {})
        log.put("intent", "pending", 1)
        with pytest.raises(ValueError, match="Unconfirmed"):
            study.verify_calls(log, {}, False)


def test_blind_diagnosis_reuses_a_probe_without_observations_in_control():
    from ablation.detection_review import diagnose

    side = {"flags": {"grain": 2}, "labels": ["repeat"], "token": "common"}
    plans = {"pair": {"tie": "abc", "sides": [side, side]}}
    data = diagnose(plans, {"common": {"status": "ok", "counts": [20, 20, 5]}})["pair"]
    assert data[study.ACTIVE] == [5, 10] and data[study.CONTROL] == [2, 4]
    failed = diagnose(plans, {"common": {"status": "TimeoutError"}})["pair"]
    assert failed[study.ACTIVE] == failed[study.CONTROL] == [2, 4]


def test_ranking_uses_weaker_suspicion_then_total_then_request_digest():
    from ablation.detection_review import rank

    def risk(a, b, tie):
        return {study.ACTIVE: [a, b], "tie": tie}

    pairs = {
        "one": risk(0, 8, "a"),
        "two": risk(2, 4, "b"),
        "three": risk(2, 4, "a"),
        "four": risk(2, 5, "d"),
    }
    assert rank(pairs, study.ACTIVE) == ["four", "three", "two", "one"]


def test_correct_refusal_is_exposed_but_never_a_target():
    from ablation.detection_results import metrics

    sample = {
        "a": dict(
            target=True,
            correct=False,
            refusal=False,
            both_right=False,
            unanswerable=False,
            route="equal",
        ),
        "b": dict(
            target=False,
            correct=True,
            refusal=True,
            both_right=False,
            unanswerable=True,
            route="base_abstention",
        ),
    }
    result = metrics(sample, {"a", "b"})
    assert result["hits"] == result["outside_hits"] == result["false_positives"] == 1
    assert result["correct_exposed"] == result["refusals_exposed"] == 1
    assert result["precision"] == "0.500000"


def test_public_priorities_reproduce_all_diagnostic_counts():
    from decimal import Decimal
    from ablation import detection_results as results, report

    rows = report.read(results.ROOT / "positions.csv")
    assert len(rows) == 600 and all(
        int(r["active_min"]) >= int(r["control_min"]) for r in rows
    )
    data = results.tables(rows)
    for name, table in data.items():
        assert report.dump(table) == (results.ROOT / (name + ".csv")).read_text()
    for cohort, limit, targets, missed in [
        ("health", 70, 97, 70),
        ("all", 89, 157, 126),
    ]:
        totals = [
            r
            for r in data["metrics"]
            if r["cohort"] == cohort
            and r["dataset"] == "total"
            and r["rule"] == "budget"
        ]
        assert len(totals) == 3
        for row in totals:
            assert (
                row["selected"] == limit
                and row["targets"] == targets
                and row["outside"] == missed
            )
            assert row["hits"] + row["false_positives"] == limit
            assert (
                row["refusals_exposed"]
                <= row["correct_exposed"]
                <= row["false_positives"]
            )
        for cut in data["cutoffs"]:
            if cut["cohort"] == cohort:
                hits = next(r["hits"] for r in totals if r["arm"] == cut["arm"])
                assert cut["low"] <= hits <= cut["high"]
    usage = report.read(results.ROOT / "usage.csv")
    assert sum(int(r["calls"]) for r in usage) == 600
    assert sum(Decimal(r["usd"]) for r in usage) <= Decimal("0.45")
