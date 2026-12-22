"""The new analyses must never change the historical endpoints."""

from collections import Counter
from unittest.mock import Mock
from xml.etree import ElementTree
import sqlite3
import pytest

from research import audit_tables as a, audit_review as review, audit_replay as replay


def test_standardization_and_schema_weights():
    # With equal weighting by family the first rate would have been 50%.
    blocks = [(1, 1, 3, 1), (8, 0, 1, 0)]
    assert a.standardized(blocks) == pytest.approx((75, 25, -50))
    with pytest.raises(ValueError):
        a.standardized([(0, 0, 2, 0)])
    rng = Mock()
    rng.choices.side_effect = [blocks, [(1, 0, 7, 7)]]
    assert a.draw([(4, blocks), (1, [(1, 0, 1, 1)])], rng) == pytest.approx(-20)


def test_threshold_does_not_select_the_best_round():
    q = [
        dict(effective_id=i, d1=s, answerable="1")
        for i, s in zip(("1", "2", "2"), ("wrong_result", a.HIT, a.HIT), strict=True)
    ]
    assert a.decision(q, "at_least_two") == "missed"
    q[1]["effective_id"] = "1"
    assert a.decision(q, "at_least_two") == "wrong_result"
    assert a.decision(q, "all_three") == "missed"
    assert a.decision(q, "refuse_all") == "missed"
    c = Counter(correct_sql=1, sql_error=1, missed=1, correct_abstention=1)
    assert a.utility(c, 10) == -200
    assert a.utility(c, 1, 0.5) == 12.5


def test_historical_score_and_zero_coverage():
    result = a.baseline()
    ElementTree.fromstring(result["risk.svg"])
    original = {
        r["dataset"]: r
        for r in a.rows((a.RUNS / "metrics.csv").read_bytes())
        if r["rep"] == "1" and r["variant"] == "d1" and r["mode"] == "primary"
    }
    for r in a.rows(result["utility.csv"]):
        old = original[r["dataset"]]
        if r["miss_cost"] == "0":
            if r["policy"] == "r1":
                assert float(r["p10"]) == float(old["rs10"])
            if r["policy"] == "refuse_all":
                assert float(r["p10"]) == a.percent(
                    int(old["n"]) - int(old["answerable"]), int(old["n"])
                )
                assert float(r["p10"]) > float(old["rs10"])
    for r in a.rows(result["risk.csv"]):
        if r["policy"] == "refuse_all":
            assert r["risk_pct"] == r["precision_pct"] == ""
            assert r["completed"] == r["calls"] == "0"


def test_strict_overlap_and_partial_controls():
    states = dict.fromkeys(a.SCENARIOS, "same")
    x = dict(
        states,
        original="eligible",
        day1="empty_null",
        day30="numeric_close",
        upper="other",
    )
    assert a.witnesses(x) == set()
    assert a.witnesses(x | {"ties": "other"}) == {"ties"}
    assert a.witnesses(x | {"episode": "failure"}) is None
    with pytest.raises(ValueError):
        a.witnesses(x | {"original": "partial"})
    with pytest.raises(ValueError):
        a.witnesses(x | {"ties": ""})
    data = a.csv_bytes([dict(x, dataset="d", ordinal="1", arm="r2")] * 2)
    with pytest.raises(ValueError, match="repeated"):
        a.checked_labels(data, {(("d", "1"), "r2")})
    groups = [({"a"}, {"b"}, {"a"}), ({"a", "b"}, {"a"}, {"a"}), (set(), {"a"}, set())]
    assert a.overlap(groups) == dict(
        n=3, r1=2, r2=3, r3=2, any_run=3, all_runs=2, common_scenario=1
    )


def test_read_only_replay_in_two_schemas(tmp_path):
    for table, col in (("history", "event"), ("inventory", "item")):
        path = tmp_path / (table + ".sqlite")
        db = sqlite3.connect(path)
        db.execute(f"create table {table}({col} integer)")
        db.execute(f"insert into {table} values(7)")
        db.commit()
        sql = f"select max({col}) from {table}"
        job = (
            "1",
            sql,
            {"r2": "select 7", "r3": sql, "mini": "select 7,8"},
            str,
            None,
            [(7,)],
        )
        i, base = replay.evaluate(job, path, 2, None)
        assert base == {"r2": "eligible", "r3": "eligible", "mini": "drift"}
        db.execute(f"insert into {table} values (8)")
        db.commit()
        db.close()
        assert replay.evaluate(job, path, 2, {i: base})[1] == {
            "r2": "other",
            "r3": "same",
        }


def test_blind_sample_and_privacy():
    selected = review.selection()
    assert len(selected) == 90 and not set(selected) & set(review.cr.sample())
    counts = Counter(group for _, group, _ in selected.values())
    assert sorted(counts.values()) == [5] * 6 + [10] * 6
    for group in counts:
        if group.endswith("control"):

            def scenes(name):
                return Counter(s for _, g, s in selected.values() if g == name)

            assert scenes(group) == scenes(group.replace("control", "divergence"))
    q, sql = review.display_pair("Patient 99999?", "select 99999", "select 99999")
    assert "99999" not in str((q, sql))
    with pytest.raises(ValueError):
        review.display_pair("Unknown", "select 55555", "select 1")


def test_vote_ignores_reference_and_invalid_runs():
    from research.audit_consistency import choose, decisions

    assert choose(["error", "error", "1"], 2) is None
    assert choose(["0", "0", "0"], 2) is None
    assert choose(["1", "2", "2"], 2) == 1
    q = [
        dict(dataset="d", ordinal="1", effective_id=str(i), answerable="1")
        for i in (1, 2, 3)
    ]
    record = dict(
        dataset="d",
        ordinal="1",
        id1="1",
        id2="2",
        id3="2",
        status1=a.HIT,
        status2="wrong_result",
        status3="wrong_result",
    )
    votes = decisions(q, record)
    assert votes == dict(
        r1=a.HIT,
        result2="wrong_result",
        result3="missed",
        text2="missed",
        text3="missed",
    )
    with pytest.raises(ValueError):
        decisions(q, record | {"id1": "0"})
    with pytest.raises(ValueError):
        decisions(q, record | {"ordinal": "2"})


def test_vote_retains_duplicate_rows_and_filters_errors(tmp_path):
    from types import SimpleNamespace
    from research.audit_vote import run_case

    path = tmp_path / "synthetic.sqlite"
    sqlite3.connect(path).close()
    case = SimpleNamespace(db=path, gold="select 1", answer=[(1,)])
    results = run_case(
        (
            case,
            1,
            str,
            str,
            None,
            ["select 1", "select 1 union all select 1", "drop table x"],
        )
    )
    assert [results[f"id{i}"] for i in (1, 2, 3)] == ["1", "2", "error"]
    assert [results[f"status{i}"] for i in (1, 2, 3)] == [
        a.HIT,
        "wrong_result",
        "sql_error",
    ]


def test_private_review_lifecycle_on_fictional_example(tmp_path, monkeypatch):
    cr, ca = review.cr, review.ca
    monkeypatch.setattr(cr, "ROOT", tmp_path)
    monkeypatch.setattr(review, "selection", lambda: {"practice": ({}, "demo", "ties")})
    monkeypatch.setattr(review, "source", lambda _: cr.demo())
    out = tmp_path / "runs" / "pilot"
    review.prepare(out)
    review.verify(out)
    archive = out / "R1.zip"
    content = archive.read_bytes()
    archive.write_bytes(content + b"trailing data")
    with pytest.raises(ValueError, match="package"):
        review.verify(out)
    archive.write_bytes(content)
    sheet = out / "PRIVATE-after-votes" / "R2.csv"
    template = sheet.read_bytes()
    sheet.write_bytes(template.replace(b"Empatar", b"Alterar"))
    with pytest.raises(ValueError, match="scenario"):
        review.verify(out)
    sheet.write_bytes(template)

    def answer(folder, role, judgment):
        key = ca.read(folder / "PRIVATE-key.json")
        packet = key["files"][role]["packet"]
        token, info = next(iter(key["packets"][packet].items()))
        ballot = dict(
            revealed=True,
            clarity="clear",
            axis="value",
            effect="different",
            intent="Fictional example",
            reason="For automated testing only",
            confidence="high",
            exposure="no",
            A="no",
            B="no",
        )
        ballot[info["reference"]] = judgment
        dest = folder / (role + ".json")
        cr.dump(
            dest,
            dict(
                version=cr.VERSION, packet=packet, kind="final", answers={token: ballot}
            ),
        )
        return dest

    analysis = out / "analysis"
    review.compare(out, answer(out, "R1", "yes"), answer(out, "R2", "no"), analysis)
    assert ca.read(analysis / "PRIVATE-agreement.json")["primary"]["matches"] == 0
    ca.close(analysis, answer(analysis / "third", "R3", "yes"), out / "closed")
    assert ca.read(out / "closed" / "PRIVATE-final.json")["counts"] == {
        "reference_only": 1
    }


def test_new_endpoints_match_manuscript_and_frozen_cohorts():
    paper = (a.ROOT / "paper/main.tex").read_text()

    def study(name):
        return a.rows((a.STUDY / name).read_bytes())

    def total(name, **where):
        (r,) = [
            r
            for r in study(name)
            if r["dataset"] == "all" and all(r[k] == v for k, v in where.items())
        ]
        return r

    for name, data in {
        **a.baseline(),
        **a.replay_tables((a.STUDY / "labels.csv").read_bytes()),
    }.items():
        assert data == (a.STUDY / name).read_bytes()
    counts = total("persistence.csv", subset="all")
    distinct = total("persistence.csv", subset="distinct_sql")
    assert (
        counts["n"] == "1899"
        and counts["common_scenario"] == counts["all_runs"] == "93"
    )
    assert (
        f"Of {counts['any_run']} affected in any run, {counts['all_runs']} diverged in all three"
        in paper
    )
    assert (
        f"{int(distinct['n']):,} questions with three distinct SQL texts, {distinct['common_scenario']}"
        in paper
    )
    mini = total("controls.csv", arm="mini")
    assert f"{mini['strict']} of {int(mini['complete']):,} eligible pairs" in paper
    joint = total("shared.csv", models="luna_and_mini")
    assert f"{joint['shared']} of {int(joint['complete']):,} questions" in paper
    mix = total("composition.csv", mode="weighted")
    assert (
        f"{float(mix['gap_pp']):.2f} points (${float(mix['low_pp']):.2f}$ to $+{float(mix['high_pp']):.2f}$)"
        in paper
    )
    assert mix["families"] == "135"
    assert sum(int(r["seen_family"]) for r in study("development.csv")) == 1037
    assert paper.index(r"\textbf{RQ3.}") < paper.index(r"\textbf{RQ1.}")
    for r in study("utility.csv"):
        if r["policy"] in {"r1", "refuse_all"} and r["miss_cost"] == "0":
            assert f"${float(r['p10']):.2f}$" in paper


def test_replication_budget_and_alignment():
    from decimal import Decimal
    from research.audit_replication import plan, project

    data = plan()
    assert data == (a.STUDY / "mini-plan.csv").read_bytes()
    rows = a.rows(data)
    assert sum(int(r["calls"]) for r in rows) == 9482
    assert sum(Decimal(r["historical_cache_usd"]) for r in rows) == Decimal("8.5792536")
    assert sum(Decimal(r["no_cache_usd"]) for r in rows) == Decimal("20.231676")
    q = dict(dataset="db", ordinal="1", answerable="1")
    with pytest.raises(ValueError, match="align"):
        project([[q]], [q | {"ordinal": "2"}])
    with pytest.raises(ValueError, match="costs"):
        project([[q]], [dict(q, input=5, cached=2, output=1, usd=0)])


def test_paired_vote_counts_match_their_comparators():
    def table(name):
        return a.rows((a.STUDY / name).read_bytes())

    summaries = {(r["dataset"], r["policy"]): r for r in table("consistency.csv")}
    assert len(summaries) == 15
    for db in a.DBS:
        first = summaries[db, "r1"]
        for q in ("2", "3"):
            control = summaries[db, "text" + q]
            vote = summaries[db, "result" + q]
            assert control["calls"] == vote["calls"] == str(int(first["n"]) * 3)
            assert control["usd"] == vote["usd"]
            for arm in (vote, control):
                assert int(arm["matches"]) == (
                    int(first["matches"])
                    + int(arm["gained_vs_r1"])
                    - int(arm["lost_vs_r1"])
                )
                assert int(arm["completed"]) + int(arm["missed"]) + int(
                    arm["correct_refusals"]
                ) == int(arm["n"])
                assert int(arm["sql_error"]) == 0
            assert int(vote["matches"]) == (
                int(control["matches"])
                + int(vote["gained_vs_text"])
                - int(vote["lost_vs_text"])
            )
    drift = table("drift.csv")
    assert len(drift) == 9 and sum(int(r["n"]) for r in drift) == 14223
    for r in drift:
        assert int(r["new_matches"]) + int(r["lost_matches"]) <= int(r["changed"])
    pooled = [r for r in table("retained.csv") if r["dataset"] == "all"]
    assert len(pooled) == 5
    for r in pooled:
        assert r["persistent"] == "93" and r["other"] == "1806"
        assert int(r["accepted_persistent"]) <= 93
        assert int(r["accepted_other"]) <= 1806
    data = (a.STUDY / "votes.csv").read_bytes()
    with pytest.raises(ValueError, match="Missing votes"):
        a.contrasts(data.splitlines(keepends=True)[0], a.utility)
    with pytest.raises(ValueError, match="Extra votes"):
        a.contrasts(data + data.splitlines(keepends=True)[1], a.utility)


def test_conditional_findings_and_vote_replay_are_explicit():
    paper = (a.ROOT / "paper/main.tex").read_text()
    files = a.contrasts((a.STUDY / "votes.csv").read_bytes(), a.utility)
    for name, data in files.items():
        assert (a.STUDY / name).read_bytes() == data
    drift = a.rows(files["drift.csv"])
    assert sum(int(r["changed"]) for r in drift) == 60
    assert "Replay changed 60 of 14,223 outcomes" in paper
    for r in a.rows(files["consistency.csv"]):
        if r["policy"] == "result2":
            assert (
                f"gained {r['gained_vs_r1']} matches and lost {r['lost_vs_r1']}"
                in paper
                or f"gained {r['gained_vs_r1']} and lost {r['lost_vs_r1']}" in paper
            )
    retained = {
        r["policy"]: r
        for r in a.rows((a.STUDY / "retained.csv").read_bytes())
        if r["dataset"] == "all"
    }
    assert retained["result3"]["accepted_persistent"] == "93"
    assert retained["text3"]["accepted_persistent"] == "0"
    assert retained["text3"]["accepted_other"] == "80"
    assert "unanimous results retained all 93 persistent divergences" in paper
    assert "80 of the other 1,806 repeated matches" in paper
