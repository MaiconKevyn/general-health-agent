from collections import Counter
import sqlite3
from contextlib import closing

import pytest

from research import h14_errors as errors
from research.h14_blank_probe import variants


def test_disjoint_recovery_evidence():
    inventory, datasets, causes, groups, controls, blanks = errors.verify()
    assert len({(x["dataset"], x["pair"]) for x in inventory}) == len(inventory) == 161
    assert len(controls) == 18 and len(datasets) == 6
    assert Counter(x["evidence"] for x in inventory) == {
        "history": 66,
        "probe_only": 38,
        "unresolved": 57,
    }
    assert (
        sum(
            bool(x["sql_probe"] or x["output_probe"]) and x["hits"] > 0
            for x in inventory
        )
        == 35
    )
    for table in (datasets, causes, groups):
        assert sum(x["misses"] for x in table) == 161
        assert all(
            x["misses"] == x["history"] + x["probe_only"] + x["unresolved"]
            for x in table
        )
        assert sum(x["sql_probe"] for x in table) == 65
        assert sum(x["output_probe"] for x in table) == 8
    for c in controls:
        assert (
            sum(c["arm"] in x["controls"].split("|") for x in inventory) == c["gains"]
        )
    for method, losses in (("length", 0), ("literal", 8)):
        rows = [x for x in blanks if x["method"] == method]
        assert sum(x["triggered"] for x in rows) == 114
        assert sum(x["answerable"] for x in rows) == 113
        assert sum(x["gains"] for x in rows) == 6
        assert sum(x["losses"] for x in rows) == losses


def test_reject_unpaired_and_invalid_annotations():
    data = errors.series.combine(errors.rows(errors.series.STUDY / "paired.csv"))
    notes = errors.rows(errors.STUDY / "annotations.csv")
    with pytest.raises(ValueError, match="Unpaired"):
        errors.combine(data, notes[::-1])
    with pytest.raises(ValueError, match="Invalid diagnostic"):
        errors.combine(
            data, [dict(notes[0], output_probe="scale", sql_probe="label"), *notes[1:]]
        )
    trials = errors.rows(errors.STUDY / "blank_trials.csv")
    with pytest.raises(ValueError, match="Unpaired"):
        errors.blank_summary(trials + trials[:1])


def test_null_sensitivity_only_changes_direct_predicates():
    sql = """SELECT "t"."x", 'note IS NULL' FROM demo t WHERE t."x" IS NOT NULL AND y IS NULL"""
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(
            "CREATE TABLE demo(x TEXT,y TEXT);INSERT INTO demo VALUES('ok',' '),(' ',NULL),('ok','x'),(NULL,NULL);"
        )
        for query in variants(sql, "sqlite").values():
            assert db.execute(query).fetchall() == [("ok", "note IS NULL")]
    assert variants(None, "sqlite") == {}
    assert variants("SELECT 'x IS NULL'", "duckdb") == {}
    assert variants("DELETE FROM demo WHERE x IS NULL", "sqlite") == {}
    assert variants("SELECT * FROM logs WHERE log IS NULL", "duckdb").keys() == {
        "literal",
        "length",
    }
