"""Validate retrospective probes and the C.3 diagnostic claims in the paper."""

import sqlite3
from collections import Counter
from contextlib import closing

import pytest

from research.c3_inventory import CONTROLS, group, rows
from research.error_inventory import OK
from research.tables import COMBINED_STUDY, ROOT

DOC = ROOT / "docs/diagnostico-baseline-c3"


def test_spelling_only_changes_unambiguous_literal(tmp_path):
    pytest.importorskip("sqlglot")
    from research.spelling_probe import respell

    db = tmp_path / "demo.sqlite"
    with closing(sqlite3.connect(db)) as connection:
        connection.executescript("""
        CREATE TABLE catalog(label TEXT);
        INSERT INTO catalog VALUES ('ok'), ('ok'), ('AA'), ('aa'), ('O''Neil');
        """)
    sql = "SELECT 'OK' FROM catalog c WHERE c.label = 'OK' -- OK"
    assert respell(db, sql) == sql.replace("= 'OK'", "= 'ok'")
    sql = "SELECT label FROM catalog WHERE label = 'o''neil'"
    assert respell(db, sql) == sql.replace("o''neil", "O''Neil")
    for condition in (
        "label='Aa'",
        "label='NONE'",
        "label='OK' COLLATE BINARY",
        "lower(label)='OK'",
        "label!='OK'",
        "label LIKE 'OK'",
    ):
        sql = f"SELECT label FROM catalog WHERE {condition}"
        assert respell(db, sql) == sql


def test_classification_priority():
    row = dict(status="wrong_result", title="1", nocase="1", empty="1", dense="1")
    assert group("ehrsql", row) == "title"
    assert group("bird", dict(status="sql_error", error="timeout")) == "timeout"


def test_c3_errors_match_all_frozen_outcomes():
    observed = rows(DOC / "erros.csv")
    errors = {(r["dataset"], r["ordinal"]): r for r in observed}
    assert len(errors) == len(observed) == 820
    for r in rows(COMBINED_STUDY / "outcomes.csv"):
        key = r["dataset"], r["ordinal"]
        if r["variant"] == "c3":
            assert (key in errors) == (r["status"] not in OK)
            if key in errors:
                assert errors[key]["status"] == r["status"]
        elif key in errors:
            assert int(errors[key][r["variant"]]) == (r["status"] in OK)
    for r in observed:
        assert int(r["never"]) == all(r[v] == "0" for v in CONTROLS)
    counts = Counter((r["dataset"], r["group"]) for r in observed)
    assert counts == {
        (r["dataset"], r["group"]): int(r["n"]) for r in rows(DOC / "grupos.csv")
    }
    sample = rows(DOC / "amostra.csv")
    assert len(sample) == 48 and all(
        r in observed and r["group"] == "other" for r in sample
    )


def test_residual_manuscript_numbers():
    paper = (ROOT / "paper/main.tex").read_text()
    errors = rows(DOC / "erros.csv")
    counts = Counter(r["status"] for r in errors)
    assert f"C.3 made {len(errors)} errors" in paper
    assert (
        f"{counts['wrong_result']} were execution mismatches, {counts['sql_error']} were SQL failures, {counts['missed']} were missed answers and {counts['unanswerable_attempt']} were attempts"
        in paper
    )
    assert (
        f"failed on {sum(int(r['never']) for r in errors)} of the {len(errors)} questions"
        in paper
    )
    groups = {(r["dataset"], r["subset"]): r for r in rows(DOC / "recortes.csv")}
    d = groups["ehrsql", "dense"]
    w = groups["ehrsql", "dense_event_window"]
    assert (
        f"Of {int(d['n']) - int(d['correct'])} failures in the clinical dense-ranking subset, {int(w['n']) - int(w['correct'])} involved"
        in paper
    )
    assert f"Spelling alone recovered {w['spelling_gains']} of these" in paper
    assert (
        f"{groups['bird', 'hint_numbers']['missed']} of {groups['bird', 'all']['missed']} missed answers"
        in paper
    )
    for r in rows(DOC / "intervencoes.csv"):
        assert int(r["net"]) == int(r["gained"]) - int(r["lost"])
        if r["probe"] == "spelling":
            summary = groups[r["dataset"], "all"]
            assert (r["gained"], r["lost"]) == (
                summary["spelling_gains"],
                summary["spelling_losses"],
            )
            assert int(r["gained"]) == sum(
                int(e["spelling_gain"]) for e in errors if e["dataset"] == r["dataset"]
            )
    assert (
        f"recovered {groups['ehrsql', 'all']['spelling_gains']} clinical matches"
        in paper
    )
