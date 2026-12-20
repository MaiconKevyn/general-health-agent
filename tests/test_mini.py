"""Shared estimands, price accounting and cross-checks against the frozen scorers."""

import csv
from pathlib import Path
import sqlite3

import pytest

from healthbench.datasets import Case
from healthbench.grounding import apply
from research.external_d1 import identity
from research.mini_generate import MODEL, usage
from research.mini_score import external_status, compare
from research.mini_tables import STUDY, compare as paired, interval, validate, verify
from research.transfer import answer_hash
from research.transfer_score import score


def test_mini_cost_and_model_guard():
    pred = dict(
        model=MODEL,
        tier="default",
        response_id="id",
        usage=dict(
            prompt_tokens=1200,
            prompt_tokens_details=dict(cached_tokens=1000),
            completion_tokens=100,
        ),
    )
    assert usage(pred)["usd"] == pytest.approx(0.000675)
    for change in [dict(model="gpt-6-luna"), dict(tier="fast"), dict(response_id="")]:
        with pytest.raises(ValueError):
            usage(dict(pred, **change))


def test_external_scorer_matches_luna_on_synthetic_inputs(tmp_path):
    db = tmp_path / "empty.sqlite"
    sqlite3.connect(db).close()
    case = Case("eicu", "1", db, "Synthetic", "SELECT 1")
    for sql in [None, "SELECT 1", "SELECT 2", "SELECT unknown_column"]:
        for ref in [None, (answer_hash(str([(1,)])), "unused")]:
            pred = dict(key=case.key, model="gpt-6-luna", sql=sql)
            assert (
                external_status(case, sql, ref, str)
                == score(case, pred, ref, identity, str)[0]
            )


def test_same_generation_three_policies(tmp_path):
    db = tmp_path / "values.sqlite"
    conn = sqlite3.connect(db)
    conn.executescript(
        "CREATE TABLE events(code TEXT); INSERT INTO events VALUES ('AB');"
    )
    conn.close()
    case = Case("eicu", "1", db, "Synthetic", "SELECT 1")
    pred = dict(sql="SELECT COUNT(*) FROM events WHERE code = 'Ab'")
    rec = apply(db, pred)
    assert rec["raw_sql"] == pred["sql"]
    ref = (answer_hash(str([(1,)])),)
    result = compare(case, pred, rec, ref, lambda sql, current_time: sql.lower(), str)
    assert result["d1"] == result["c3"] == result["case_c3"] == "wrong_result"
    assert (
        result["case_d1"] == result["case_nocase"] == result["nocase"] == "correct_sql"
    )


def test_paired_and_families():
    a, b = "correct_sql", "wrong_result"
    assert paired([a, b, a], [b, a, b]) == dict(
        before=2, after=1, gained=1, lost=2, delta_pp=-33.3333
    )
    first = dict(answerable="1", family="1", c3=b, d1=a)
    second = dict(first, c3=a, d1=b)
    stats = interval(
        [(first, [first, second, second]), (second, [second] * 3)], "", draws=100
    )
    assert stats["families"] == 1
    assert stats["mini"] == 0
    assert stats["difference_lo"] == stats["difference_hi"] == 66.6667


def test_bad_edits_and_charged_tokens():
    row = dict(
        dataset="spider",
        answerable="1",
        validation="unchanged",
        checks=0,
        replaced=0,
        ambiguous=0,
        input=1000,
        output=0,
        cached=0,
        usd="0.00075",
        c3="correct_sql",
        d1="correct_sql",
        nocase="correct_sql",
        case_c3="",
        case_d1="",
        case_nocase="",
    )
    validate(row, row)
    for change in [dict(d1="wrong_result"), dict(cached=1200), dict(nocase="missed")]:
        with pytest.raises(ValueError):
            validate(dict(row, **change), row)


ARCHIVE = (
    Path(__file__).resolve().parents[1] / "paper/history/2026-12-20-layout-excerpts.tex"
).read_text()


def test_public_receipt_and_manuscript():
    verify()
    paper = (Path(__file__).resolve().parents[1] / "paper/main.tex").read_text()
    assert MODEL in paper
    with (STUDY / "intervals.csv").open() as f:
        iv = next(row for row in csv.DictReader(f) if row["dataset"] == "mimic_iv")
    effect = "by {:.2f} points ({:.2f} to {:.2f})".format(
        *(float(iv[k]) for k in ("mini", "mini_lo", "mini_hi"))
    )
    assert effect in paper
    assert "Mini vs." not in paper
    with (STUDY / "metrics.csv").open() as stream:
        metrics = {
            (r["dataset"], r["variant"]): r
            for r in csv.DictReader(stream)
            if r["mode"] == "primary"
        }
    with (STUDY / "paired.csv").open() as stream:
        contrasts = [
            r
            for r in csv.DictReader(stream)
            if r["mode"] == "primary" and r["control"] == "luna_d1"
        ]
    labels = ["Spider", "BIRD", "MIMIC-IV", "eICU", "MIMIC-III"]
    for label, r in zip(labels, contrasts, strict=True):
        values = (
            [label]
            + [
                f"{100 * int(metrics[r['dataset'], v]['correct_sql']) / int(r['answerable']):.2f}"
                for v in ("luna_d1", "mini_c3", "mini_d1")
            ]
            + [r["gained"], r["lost"]]
        )
        higher = 1 if float(values[1]) > float(values[3]) else 3
        values[higher] = rf"\textbf{{{values[higher]}}}"
        assert " & ".join(values) in ARCHIVE


def test_clinical_losses_and_ambiguous_cases():
    with (STUDY / "transitions.csv").open() as stream:
        rows = [
            r
            for r in csv.DictReader(stream)
            if r["dataset"] in {"mimic_iv", "eicu", "mimic_iii"}
        ]
    lost = [
        r
        for r in rows
        if r["luna_d1"] == "correct_sql" and r["mini_d1"] != "correct_sql"
    ]

    def count(label):
        return sum(int(r["n"]) for r in lost if r["mini_d1"] == label)

    paper = (Path(__file__).resolve().parents[1] / "paper/main.tex").read_text()
    assert (
        f"{count('wrong_result')} were executable mismatches, {count('missed')} refusals and {count('sql_error')} SQL failures"
        in ARCHIVE
    )
    refusals = [
        sum(int(r["n"]) for r in rows if r[m] == "correct_abstention")
        for m in ("luna_d1", "mini_d1")
    ]
    assert f"from {refusals[0]:,} to {refusals[1]:,} of 1,408" in ARCHIVE
    with (STUDY / "outcomes.csv").open() as stream:
        items = list(csv.DictReader(stream))
    extra = [
        r for r in items if r["nocase"] == "correct_sql" and r["d1"] != "correct_sql"
    ]
    assert len(extra) == 3 and all(
        r["dataset"] == "bird" and r["ambiguous_fields"] == "patient.diagnosis"
        for r in extra
    )
    recovered = [
        r
        for r in items
        if r["dataset"] == "mimic_iv"
        and r["d1"] == "correct_sql"
        and r["c3"] != "correct_sql"
    ]
    assert f"All {len(recovered)} MIMIC-IV recoveries" in paper
    assert all(
        set(r["edited_fields"].split("|"))
        <= {"d_icd_diagnoses.long_title", "d_icd_procedures.long_title"}
        for r in recovered
    )
