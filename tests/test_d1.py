import sqlite3
from contextlib import closing
from unittest.mock import Mock
import json
from healthbench import d1, grounding


def test_same_call_with_local_value_validation(tmp_path):
    db = tmp_path / "example.sqlite"
    with closing(sqlite3.connect(db)) as con:
        con.executescript(
            "CREATE TABLE events(kind TEXT); INSERT INTO events VALUES ('abc'),('Z'),('z');"
        )
    sql = "SELECT COUNT(*) FROM events e WHERE e.kind = 'ABC'"
    client = Mock()
    r = client.chat.completions.create.return_value
    r.choices = [Mock(finish_reason="stop")]
    r.choices[0].message.content = json.dumps({"sql": sql})
    result = d1.ask(client, "model", db, "How many ABC events?")
    client.chat.completions.create.assert_called_once()
    assert result["raw_sql"] == sql and result["rows"] == [(1,)]
    assert result["sql"] == sql.replace("ABC", "abc")
    for query in [
        None,
        sql.replace("ABC", "Z"),
        sql.replace("ABC", "missing"),
        sql + " COLLATE BINARY",
        sql + "; DELETE FROM events",
    ]:
        assert grounding.validate_sql(db, query)[0] == query


def test_bound_sources_and_safe_literals(tmp_path):
    db = tmp_path / "example.sqlite"
    with closing(sqlite3.connect(db)) as con:
        con.executescript("""
        CREATE TABLE events(kind TEXT);
        INSERT INTO events VALUES ('O''Neil'),('O''Neil'),('a');
        CREATE TABLE other(kind TEXT);
        INSERT INTO other VALUES ('b');
        """)
    sql = "SELECT 'o''neil' FROM events e JOIN other o ON e.kind=o.kind WHERE e.kind='o''neil' OR o.kind='B' -- 'B'"
    after, trace = grounding.validate_sql(db, sql)
    assert after == sql.replace("e.kind='o''neil'", "e.kind='O''Neil'").replace(
        "o.kind='B'", "o.kind='b'"
    )
    assert len(trace["checks"]) == 2
    for q in [
        "SELECT * FROM events e, other o WHERE kind='A'",
        "WITH events AS (SELECT 'A' kind) SELECT kind FROM events WHERE kind='A'",
        "SELECT * FROM events WHERE kind LIKE 'A'",
        "SELECT * FROM events WHERE lower(kind)='A'",
        "SELECT * FROM events WHERE kind='A' COLLATE NOCASE",
        "SELECT * FROM events WHERE kind='broken",
        "SELECT * FROM events WHERE kind='A'; SELECT 'B'",
    ]:
        assert grounding.validate_sql(db, q)[0] == q


def test_budget_preserves_entire_prediction(tmp_path, monkeypatch):
    db = tmp_path / "example.sqlite"
    with closing(sqlite3.connect(db)) as con:
        con.executescript("CREATE TABLE t(x TEXT); INSERT INTO t VALUES('a'),('b');")
    monkeypatch.setattr(grounding, "MAX_LOOKUPS", 1)
    sql = "SELECT * FROM t WHERE x='A' OR x='B'"
    assert grounding.validate_sql(db, sql) == (sql, {"status": "budget", "checks": []})
    denied = grounding.apply(db, {"sql": None})
    assert denied["raw_sql"] is denied["sql"] is None
    assert denied["grounding"]["status"] == "skipped"
    assert "sql" not in grounding.apply(db, {"invalid": True})


def test_bootstrap_keeps_whole_families():
    from research.d1_tables import bootstrap

    rows = [dict(family=1, delta=1), dict(family=1, delta=-1), dict(family=2, delta=1)]
    stats = bootstrap(rows, 1000)
    assert (
        stats["low_pp"] == 0
        and stats["high_pp"] == 100
        and stats["delta_pp"] == 33.3333
    )
    assert stats["improved"] == 1 and stats["worse"] == 0


def test_trace_requires_original_response(tmp_path):
    import pytest
    from healthbench.run import save
    from healthbench.prepare import digest
    from research.d1_freeze import audit_pair

    path = tmp_path / "raw.json"
    other = tmp_path / "out.json"
    raw = dict(sql="SELECT 'ABC'", response_id="first")
    save(path, raw)
    record = dict(
        **raw,
        raw_sql=raw["sql"],
        source_sha256=digest(path),
        grounding=dict(status="skipped", checks=[], elapsed_s=0),
    )
    save(other, record)
    assert audit_pair(path, other)["checks"] == 0
    save(other, dict(record, response_id="second"))
    with pytest.raises(ValueError, match="identity"):
        audit_pair(path, other)
    save(other, dict(record, sql="SELECT 'XYZ'"))
    with pytest.raises(ValueError, match="trace"):
        audit_pair(path, other)


def test_archived_paired_validation_and_control():
    from research.d1_tables import STUDY, ROOT, SIZES, read_rows

    def rows(name):
        return read_rows((STUDY / (name + ".csv")).read_bytes())

    paper = (ROOT / "paper/history/2026-12-20-mini.tex").read_text()
    section = paper.split("% BEGIN VALIDATION\n")[1].split("% END VALIDATION")[0]
    scores = {(r["dataset"], r["variant"]): r for r in rows("metrics")}
    fields = rows("fields")
    control = rows("nocase")
    trace = rows("trace")
    final = [r for r in rows("outcomes") if r["variant"] == "d1"]
    assert len(control) == sum(SIZES.values())
    for c, t, y in zip(control, trace, final, strict=True):
        for k in ["dataset", "ordinal"]:
            assert c[k] == t[k] == y[k]
        assert c["d1"] == c["nocase"] == y["status"]
        assert int(c["checked"]) == bool(int(t["checks"]))
    assert f"All {sum(int(c['checked']) for c in control)} reexecuted queries" in paper
    assert len(section.splitlines()) == len(SIZES)
    for r in rows("validation"):
        d = r["dataset"]
        label = "Spider" if d == "spider" else d.upper()
        hits = [int(scores[d, k]["correct_sql"]) for k in ("c3r", "d1")]
        n = int(scores[d, "d1"]["answerable"])
        before, after = [f"{h} ({100 * h / n:.2f})" for h in hits]
        delta = hits[1] - hits[0]
        assert delta == int(r["gained"]) - int(r["lost"])
        assert (
            f"""{label} & {before} & {after} & {r["changed"]} & {r["gained"]} & {r["lost"]} & {100 * delta / n:+.2f}\\\\"""
            in section
        )
        parts = [f for f in fields if f["dataset"] == d]

        def count(key, parts=parts):
            return sum(int(f[key]) for f in parts)

        for key in ["gained", "lost"]:
            assert count(key) == int(r[key])
        assert count("kept_wrong") + count("kept_correct") == int(
            r["unchanged_correctness"]
        )
    clinical = sum(
        int(f["gained"])
        for f in fields
        if f["dataset"] == "ehrsql" and "long_title" in f["fields"]
    )
    assert f"{clinical} involved diagnosis or procedure titles" in paper
    (ci,) = rows("clinical_bootstrap")
    assert f"""{float(ci["low_pp"]):.2f} to {float(ci["high_pp"]):.2f}""" in paper


def test_nocase_control_does_not_require_uniqueness():
    from research.d1_control import nocase

    sql = "SELECT 'A' FROM t WHERE x='A' AND y='b'"
    checks = [
        dict(end=sql.index(" AND"), decision="ambiguous"),
        dict(end=len(sql), decision="exact"),
    ]
    assert (
        nocase(sql, checks)
        == "SELECT 'A' FROM t WHERE x='A' COLLATE NOCASE AND y='b' COLLATE NOCASE"
    )
