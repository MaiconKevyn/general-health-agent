import csv
import sqlite3

import pytest

from research.external_d1 import normalized
from research.external_d1_tables import STUDY, aligned, baseline, verify
from research.year_audit import recover, recompute
from research.tables import ROOT
from healthbench.grounding import validate_sql


def post(sql, current_time):
    return sql.lower().replace("%y", "%Y").replace("current_time", f"'{current_time}'")


def read(name):
    with (STUDY / name).open(newline="") as f:
        return list(csv.DictReader(f))


def test_lowercase_hides_validation(tmp_path):
    db = tmp_path / "test.sqlite"
    sql = "SELECT 'ABC' FROM t WHERE x='ABC' OR x='Def'"
    with sqlite3.connect(db) as con:
        con.executescript(
            "CREATE TABLE t(x TEXT); INSERT INTO t VALUES('abc'), ('def');"
        )
    corrected, trace = validate_sql(db, sql)
    checks = trace["checks"]
    assert len(checks) == 2
    standard, preserve, fallback = normalized(sql, checks, post)
    assert not fallback and preserve == "select 'abc' from t where x='ABC' or x='Def'"
    assert normalized(corrected, checks, post) == (standard, standard, False)
    assert normalized(sql, checks, post, True)[1].count("COLLATE NOCASE".lower()) == 2
    assert normalized(None, [], post) == (None, None, False)


def test_year_token_round_trip():
    sql = "SELECT strftime('%Y', current_time) FROM t WHERE x='ABC'"
    checks = [dict(start=sql.index("'ABC'"), end=len(sql))]
    standard, preserve, fallback = normalized(sql, checks, post)
    assert fallback and standard == preserve
    assert recover(sql, checks, post) == (standard, standard.replace("'abc'", "'ABC'"))
    assert "%Y" in standard and "2105" in standard
    assert recover(sql, checks, post, True)[1].endswith("'ABC' collate nocase")


def test_refuse_different_outcome_for_identical_statement():
    source = baseline()[0]
    obs = read("outcomes.csv")[0]
    with pytest.raises(ValueError, match="drift"):
        aligned(
            source,
            dict(
                obs, d1="correct_sql" if obs["c3"] != "correct_sql" else "wrong_result"
            ),
        )


def test_external_study_and_year_supplement():
    verify()
    assert recompute(read("year_cases.csv")) == (STUDY / "year_pairs.csv").read_bytes()
    rows = read("outcomes.csv")
    assert all(r["c3_id"] == r["d1_id"] for r in rows)
    assert sum(bool(r["fallback"]) for r in rows) == len(read("year_cases.csv"))
    expected = {
        (r["dataset"], r["ordinal"])
        for r in rows
        if "sql_error"
        in (
            s := {
                r[k]
                for k in ("c3", "d1", "nocase", "case_c3", "case_d1", "case_nocase")
            }
        )
        and len(s) > 1
    }
    assert expected == {(r["dataset"], r["ordinal"]) for r in read("replay.csv")}


def test_archived_external_spelling_table():
    paper = (ROOT / "paper/history/2026-12-20-mini.tex").read_text()
    section = paper.split("% BEGIN EXTERNAL-VALUES\n")[1].split(
        "% END EXTERNAL-VALUES"
    )[0]
    lookup = {(r["dataset"], r["mode"], r["variant"]): r for r in read("metrics.csv")}
    for d, name in [("eicu", "eICU"), ("mimic_iii", "MIMIC-III")]:
        for mode, label in [("published", "Original"), ("preserve", "Preserve")]:
            a, b, c = [lookup[d, mode, v] for v in ("c3", "d1", "nocase")]
            delta = (
                100
                * (int(b["correct_sql"]) - int(a["correct_sql"]))
                / int(a["answerable"])
            )
            cells = [
                name,
                label,
                a["correct_sql"],
                b["correct_sql"],
                c["correct_sql"],
                f"{delta:+.2f}",
            ]
            assert " & ".join(cells) + r"\\" in section
