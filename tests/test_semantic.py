from collections import Counter
from contextlib import closing
import sqlite3

import pytest

from research.semantic import features, shape
from research.semantic_followup import intervention
from research.semantic_probes import shifted
from research.semantic_tables import STUDY, outcome, rows, verify
from research.tables import ROOT


def test_binary_requires_reference_predicate_and_numeric_scalar():
    assert features("select count(*)>0 as x from t") == ("existence", 0)
    assert features("select (a>b) as result from t where date(a) > date(b)") == (
        "boolean",
        1,
    )
    assert features("select count(*) from t where x>0") == ("other", 0)
    assert features("select 1, x>0 from t") == ("other", 0)
    item = dict(kind="boolean", gold_shape="1", replay="stable")
    assert outcome(dict(item, pred_shape=shape([(0.0,)]))) == "fn"
    for result in ([], [(None,)], [("0",)], [(0,), (0,)], [(1, 0)]):
        assert outcome(dict(item, pred_shape=shape(result))) == "other"
    assert outcome(dict(item, pred_shape="0", replay="failed")) == "other"
    assert outcome(dict(item, kind="other", pred_shape="0")) == ""


@pytest.mark.parametrize(
    ("days", "expected"), [(30, "2024-02-29"), (365, "2023-03-31")]
)
def test_independent_temporal_copy(tmp_path, days, expected):
    db = tmp_path / "input database.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("create table t(k integer, name text, a timestamp, b TIMESTAMP)")
        conn.execute("insert into t values(1,'2024-03-30','2024-03-30 19:02:00',NULL)")
        conn.commit()
    original = db.read_bytes()
    target = tmp_path / "shifted.sqlite"
    assert shifted(db, target, days) == dict(columns=2, values=1, nulls=1)
    with closing(sqlite3.connect(target)) as conn:
        assert conn.execute("select * from t").fetchall() == [
            (1, "2024-03-30", expected + " 19:02:00", None)
        ]
    with pytest.raises(ValueError):
        shifted(db, db, days)
    assert original == db.read_bytes()


def test_window_repair_requires_one_target():
    stmt = "select * from t where k=1 and l.charttime >= datetime('2100-12-31 23:59:00','-1 month') AND l.charttime <= '2100-12-31 23:59:00'"
    assert (
        intervention("v516", stmt)
        == "select * from t where k=1 and l.charttime >= '2100-11-01' AND l.charttime < '2100-12-01'"
    )
    for invalid in ("select 1", stmt + " union " + stmt):
        with pytest.raises(ValueError):
            intervention("v516", invalid)


def test_published_semantic_results():
    verify()
    data = rows((STUDY / "cases.csv").read_bytes())
    assert Counter(filter(None, map(outcome, data))) == dict(
        fn=32, fp=8, tp=317, tn=33, other=27
    )
    assert Counter(
        outcome(r) for r in data if r["test"] == "window" and r["recovered"] == "1"
    ) == dict(fn=9, fp=4)
    assert sum(r["test"] == "tolerance" and r["recovered"] == "1" for r in data) == 4
    assert Counter(r["strata"] for r in data if r["test"] == "witness") == dict(
        boolean_hit=6, time_hit=5
    )
    table = []
    for name, title in zip(
        ("mimic_iv", "eicu", "mimic_iii"),
        ("MIMIC-IV", "eICU", "MIMIC-III"),
        strict=True,
    ):
        group = [r for r in data if r["dataset"] == name]
        t = Counter(map(outcome, group))
        witnesses = sum(
            r["test"] == "witness" and r["strata"] == "boolean_hit" for r in group
        )
        table.append(
            f"{title} & {t['tp'] + t['fn']} & {t['tn'] + t['fp']} & {t['fn']} & {t['fp']} & {t['tp'] + t['tn']} & {witnesses}"
            + r"\\"
        )
    paper = (ROOT / "paper/main.tex").read_text()
    totals = Counter(map(outcome, data))
    assert (
        f"{totals['fn']} false negatives among {totals['tp'] + totals['fn']} positives"
        in paper
    )
    assert (
        totals["fp"] == 8
        and f"eight false positives among {totals['tn'] + totals['fp']} negatives"
        in paper
    )
    for path in [
        "paper/history/2026-12-20-layout-excerpts.tex",
        "paper/history/2026-12-19-semantic.tex",
    ]:
        audit = (
            (ROOT / path)
            .read_text()
            .split("% BEGIN SEMANTIC\n")[1]
            .split("% END SEMANTIC")[0]
        )
        assert audit.strip().splitlines() == table
