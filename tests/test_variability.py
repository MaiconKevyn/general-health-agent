"""Small paired examples, protocol invariants and independent publication checks."""

import csv
import statistics

import pytest

from research import variability_tables as vt
from research.variability_freeze import generation_id, validate_prediction
from research.variability_score import variants


def case(family, raw, validated):
    def status(hit):
        return "correct_sql" if hit else "wrong_result"

    return [
        dict(
            family=family,
            answerable="1",
            c3=status(a),
            d1=status(b),
            effective_id=i + 1,
            raw_id=i + 1,
            d1_id=i + 1,
            input=23,
            validation="changed" if a != b else "skipped",
        )
        for i, (a, b) in enumerate(zip(raw, validated, strict=True))
    ]


def test_family_is_the_unit_of_resampling():
    # One family of two questions. Every draw must keep all six decisions together.
    data = [case(1, [0, 0, 0], [0, 1, 1]), case(1, [1, 1, 1], [1, 1, 1])]
    r = vt.bootstrap(data, draws=200)
    assert r["families"] == 1
    assert r["ex"] == r["ex_lo"] == r["ex_hi"] == 83.3333
    assert r["gain"] == r["gain_lo"] == r["gain_hi"] == 33.3333
    assert r["unstable"] == r["unstable_lo"] == r["unstable_hi"] == 50
    # A third, smaller family must not get equal question weight in the point estimate.
    data.append(case(2, [1, 1, 1], [0, 0, 0]))
    r = vt.bootstrap(data, draws=500)
    assert r["gain"] == -11.1111 and r["gain_lo"] == -100 and r["gain_hi"] == 33.3333
    assert r == vt.bootstrap(data, draws=500)


def test_no_variation_in_mean_can_hide_switches():
    data = [case(1, [0, 1, 0], [0, 1, 0]), case(1, [1, 0, 1], [1, 0, 1])]
    assert vt.spread([50, 50, 50])["sd"] == 0
    assert vt.spread([50, 51, 52])["sd"] == 1
    assert (
        vt.changes(data, 1, 2, "d1")["improved"]
        == vt.changes(data, 1, 2, "d1")["worsened"]
        == 1
    )
    assert vt.consistency(data)["all_executed"] == 2
    assert vt.distribution(data, "d1", vt.HIT)["unstable_pct"] == 100


def test_zero_means_no_sql():
    index = {}
    assert [generation_id(index, s) for s in (None, "A", "A", "B", None)] == [
        0,
        1,
        1,
        2,
        0,
    ]


def test_invalid_local_change_rejected():
    src = dict(key="k", response_id="r", model="gpt-6-luna", sql="SELECT 'X'")
    result = dict(
        src,
        raw_sql=src["sql"],
        sql="SELECT 'x'",
        grounding=dict(status="changed", checks=[]),
    )
    with pytest.raises(ValueError, match="outside"):
        validate_prediction(src, result)
    result["grounding"]["checks"].append(dict(start=7, end=10, decision="replaced"))
    validate_prediction(src, result)
    with pytest.raises(ValueError, match="pairing"):
        validate_prediction(src, dict(result, response_id="wrong"))


def test_one_score_per_unique_effective_statement(monkeypatch):
    from types import SimpleNamespace
    from research import variability_score as vs

    statements = []

    def score(c, record, *args):
        statements.append(record["sql"])
        return (
            "correct_sql" if record["sql"].endswith("'X'") else "wrong_result",
            False,
        )

    monkeypatch.setattr(vs, "score", score)
    pred = dict(
        raw_sql="select 'x'",
        sql="select 'X'",
        grounding={"checks": [dict(start=7, end=10)]},
    )
    result = variants(
        SimpleNamespace(dataset="eicu"),
        pred,
        None,
        lambda sql, current_time: sql.lower(),
        None,
    )
    assert result["c3"] == result["d1"] == result["case_c3"] == "wrong_result"
    assert result["case_d1"] == "correct_sql"
    assert statements == ["select 'x'", "select 'X'"]


def read(name):
    with (vt.STUDY / name).open() as f:
        return list(csv.DictReader(f))


def test_verify_release_and_reject_drift():
    vt.verify()
    rows = read("outcomes.csv")
    for bad in (rows[:-1], [rows[0], *rows], [dict(rows[0], family="-1"), *rows[1:]]):
        with pytest.raises(ValueError):
            list(vt.groups(vt.csv_bytes(bad)))


def test_independent_counts_and_paper():
    source = read("outcomes.csv")
    paper = (vt.ROOT / "paper/main.tex").read_text()
    block = paper.split("% BEGIN VARIABILITY\n")[1].split("% END VARIABILITY")[0]
    lines = block.strip().splitlines()
    assert len(lines) == 3
    for line, (db, (n, ans, _)) in zip(lines, vt.SIZES.items(), strict=True):
        rows = [r for r in source if r["dataset"] == db]
        assert len(rows) == 3 * n
        correct = [
            {
                r["ordinal"]
                for r in rows
                if r["rep"] == str(i) and r["d1"] == "correct_sql"
            }
            for i in (1, 2, 3)
        ]
        never_stable = set.union(*correct) - set.intersection(*correct)
        values = [100 * len(group) / ans for group in correct]
        avg, sd = statistics.mean(values), statistics.stdev(values)
        assert [x.strip() for x in line.rstrip("\\").split("&")[1:]] == [
            *(f"{x:.2f}" for x in values),
            f"{avg:.2f}",
            f"{sd:.2f}",
            str(len(never_stable)),
        ]
        s = next(
            r
            for r in read("stability.csv")
            if r["dataset"] == db
            and r["mode"] == "primary"
            and r["variant"] == "d1"
            and r["subset"] == "answerable"
        )
        assert int(s["unstable"]) == len(never_stable)
        assert int(s["success_3"]) == len(set.intersection(*correct))
        assert int(s["success_0"]) == ans - len(set.union(*correct))


def test_usage_cost_and_invalid_token_split():
    row = dict(input=200, output=100, cached=50, written=100, long_write=10)
    assert vt.cost(row) == vt.Decimal("0.000069250")
    with pytest.raises(ValueError, match="token ledger"):
        vt.cost(dict(row, cached=101))


def test_declines_are_distinct_from_execution_errors():
    cases = [
        [
            dict(answerable="0", d1=status, effective_id=i)
            for i, status in enumerate(
                ["correct_abstention", "unanswerable_attempt", "sql_error"]
            )
        ]
    ]
    assert vt.changes(cases, 0, 1, "d1")["worsened"] == 1
    assert vt.changes(cases, 1, 2, "d1")["switched"] == 0
    assert vt.distribution(cases, "d1", vt.DECLINE)["success_1"] == 1


def test_report_offline_aggregates_only(tmp_path, monkeypatch):
    from research import variability_report as vr

    monkeypatch.setattr(vr, "verify", lambda p: None)
    dest = tmp_path / "report.html"
    vr.report(vt.STUDY, dest)
    html = dest.read_text()
    assert "__DATA__" not in html and "https:" not in html
    assert all(
        k not in html for k in ("ordinal", "response_id", "raw_id", "effective_id")
    )
    with pytest.raises(FileExistsError):
        vr.report(vt.STUDY, dest)


def test_paper_switches_and_gains():
    paper = (vt.ROOT / "paper/main.tex").read_text()
    consistency = read("consistency.csv")
    active = sum(int(r["all_executed"]) for r in consistency)
    switches = sum(int(r["unstable"]) for r in consistency)
    assert f"{switches} of 3,333 answerable questions" in paper
    assert f"{active} produced executable queries" in paper
    refused = sum(
        int(r["unstable"])
        for r in read("stability.csv")
        if (r["mode"], r["subset"], r["variant"]) == ("primary", "unanswerable", "d1")
    )
    assert f"{refused} of 1,408 unanswerable" in paper
    for r in read("intervals.csv"):
        if float(r["gain"]):
            assert f"{float(r['gain']):.2f} points" in paper
            assert f"{float(r['gain_lo']):.2f} to {float(r['gain_hi']):.2f}" in paper
    calls = read("usage.csv")
    assert sum(int(r["calls"]) for r in calls) == 14223
    new = sum(vt.Decimal(r["usd"]) for r in calls if r["rep"] != "1")
    assert f"US\\${new:.2f}" in paper
