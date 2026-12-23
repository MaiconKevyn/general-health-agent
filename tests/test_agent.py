from contextlib import closing
import json
import sqlite3

import pytest

from healthbench.adapters.sqlite import SQLite
from healthbench.agent import Agent, Knowledge, prepare
from healthbench.components import output_rules
from healthbench.config import PRESETS, Config

GLOSSARY = {"c0": "Sales territory", "c1": "Registration date", "c2": None}


def test_selected_v1_checks_spelling_without_prompting_with_values(
    path, table, provider
):
    raw = f"SELECT COUNT(*) FROM {table} WHERE region='ALBERTA'"
    client = provider({"sql": raw})
    ask = prepare(SQLite(path), PRESETS["selected-v1"], client, "m")
    result = ask("How many in Alberta?")
    assert len(client.requests) == 1
    assert "evidence" not in client.body() and result["provenance"] == {}
    assert output_rules.INSTRUCTIONS in client.requests[0]["messages"][0]["content"]
    assert result["rows"] == [(2,)] and result["sql"] == raw.replace(
        "ALBERTA", "Alberta"
    )


@pytest.mark.parametrize("repair_sql", [None, "SELECT 1 WHERE 0"])
def test_selected_v1_reviews_only_once(path, table, provider, repair_sql):
    first = f"SELECT amount FROM {table}"
    client = provider({"sql": first}, {"sql": repair_sql})
    result = prepare(SQLite(path), PRESETS["selected-v1"], client, "m")("Amounts?")
    assert len(client.requests) == 2
    assert "evidence" not in client.body(0)
    assert client.body()["evidence"] == dict(
        previous_sql=first, execution_signal="all_null"
    )
    assert result["signal"] == ("abstained" if repair_sql is None else "empty")


def test_one_call_and_local_spelling(path, table, provider):
    sql = f"SELECT COUNT(*) FROM {table} e WHERE e.region='ALBERTA'"
    client = provider({"sql": sql})
    result = prepare(SQLite(path), PRESETS["d1"], client, "m")("How many in alberta?")
    assert result["rows"] == [(2,)] and result["raw_sql"] == sql
    assert result["sql"] == sql.replace("ALBERTA", "Alberta")
    assert len(client.requests) == 1 and client.requests[0]["store"] is False
    values = client.body()["evidence"]["candidate_database_values"]
    assert values == [{"table": table, "column": "region", "values": ["Alberta"]}]


def test_removing_a_component_changes_only_its_evidence(path, table, provider):
    client = provider(GLOSSARY, {"sql": None})
    k = Knowledge(SQLite(path), client, "m")
    q = "How many in alberta per territory?"
    full, _ = Agent(k, Config()).evidence(q)
    assert set(full) == {"candidate_database_values", "semantic_catalog"}
    assert f"{table}.region" in full["semantic_catalog"]["entries"]
    without, _ = Agent(k, PRESETS["cpt_noval"]).evidence(q)
    assert without == {"semantic_catalog": full["semantic_catalog"]}
    bare, _ = Agent(k, PRESETS["cpt_none"]).evidence(q)
    assert bare == {"candidate_database_values": full["candidate_database_values"]}
    # Without any description the request is the baseline request.
    assert bare == Agent(k, PRESETS["d1"]).evidence(q)[0]
    assert Agent(k, PRESETS["a"]).evidence(q)[0] is None
    # Two raw drafts are the same request with and without spelling.
    a = Agent(k, PRESETS["cpt_noground"])
    assert a.finish({"sql": "SELECT 1"})["grounding"] is None
    assert len(client.requests) == 1


def test_induction_never_sees_a_question_or_a_value(path, provider, tmp_path):
    client = provider(GLOSSARY, {"sql": None})
    cache = tmp_path / "cache"
    ask = prepare(SQLite(path), Config(), client, "m", cache=cache)
    assert ask("Which territory is the secret one?")["status"] == "abstained"
    text = json.dumps(client.requests[0]["messages"])
    assert "Alberta" not in text and "secret" not in text
    (file,) = cache.glob("*.json")
    assert file.stat().st_mode & 0o077 == 0
    assert "Alberta" not in file.read_text() and "secret" not in file.read_text()
    prepare(SQLite(path), Config(), client, "m", cache=cache)("Another territory?")
    assert len(client.requests) == 3  # One induction in total.


def test_provenance_prefers_the_authorized_dictionary(path, table, provider):
    client = provider(GLOSSARY, {"sql": None})
    document = {"tables": {table: {"columns": {"region": "Health district"}}}}
    k = Knowledge(SQLite(path), client, "m", document)
    field = f"{table}.region"
    both = Agent(k, PRESETS["h10"]).evidence("Which district?")[1][field]
    assert both["documented"] == "Health district" and "inferred" not in both
    autonomous = Agent(k, Config()).evidence("Which territory?")[1][field]
    assert autonomous["inferred"] == "Sales territory"
    assert "documented" not in autonomous
    assert Agent(k, Config()).evidence("Which district?")[1] == {}
    confirmed = Agent(k, Config(), {field: "Clinic area"})
    assert confirmed.evidence("Which clinic?")[1][field]["confirmed"] == "Clinic area"


@pytest.mark.parametrize(
    ("where", "signal"),
    [("nothing='x'", "sql_error"), ("region='Nowhere'", "empty"), ("1", "all_null")],
)
def test_repair_reviews_once_without_showing_rows(path, table, provider, where, signal):
    first = f"SELECT amount FROM {table} WHERE {where}"
    fixed = f"SELECT COUNT(*) FROM {table}"
    client = provider(GLOSSARY, {"sql": first}, {"sql": fixed})
    result = prepare(SQLite(path), PRESETS["repair"], client, "m")("How many?")
    assert result["rows"] == [(3,)] and result["first_signal"] == signal
    evidence = client.body()["evidence"]
    assert evidence["execution_signal"] == signal
    assert evidence["previous_sql"] == first
    assert len(client.requests) == 3 and len(result["calls"]) == 2


@pytest.mark.parametrize("sql", [None, "SELECT 1", "DELETE FROM x"])
def test_repair_leaves_answers_refusals_and_blocks_alone(path, provider, sql):
    client = provider(GLOSSARY, {"sql": sql})
    result = prepare(SQLite(path), PRESETS["repair"], client, "m")("How many?")
    assert len(client.requests) == 2
    expected = {None: "abstained", "SELECT 1": "executed"}.get(sql, "failed")
    assert result["status"] == expected


def test_invalid_answers_fail_and_a_changed_database_stops(path, table, provider):
    ask = prepare(SQLite(path), PRESETS["d1"], provider("not json"), "m")
    result = ask("How many?")
    assert (result["status"], result["signal"]) == ("failed", "invalid")
    with closing(sqlite3.connect(path)) as db:
        db.executescript(f"INSERT INTO {table} VALUES('Yukon','2020-01-04',1);")
    with pytest.raises(ValueError, match="changed"):
        ask("How many?")


def test_reference_time_and_dialect(path, provider):
    client = provider({"sql": None})
    db = SQLite(path)
    db.dialect = "DuckDB"
    prepare(db, PRESETS["a"], client, "m")("Today?", "2020-01-01")
    assert client.body()["reference_time"] == "2020-01-01"
    system = client.requests[0]["messages"][0]["content"]
    assert "DuckDB" in system and "SQLite" not in system


def test_configuration_rejects_unknown_combinations():
    for bad in (dict(descriptions="x"), dict(retrieval="x")):
        with pytest.raises(ValueError):
            Config(**bad)
    with pytest.raises(ValueError):
        Config(descriptions="both", retrieval="simple")


@pytest.mark.parametrize(
    "initial,expected",
    [
        (None, "no_sql"),
        ("SELECT 0", "ok"),
        ("SELECT 1 WHERE 0", "ok"),
        ("SELECT NULL", "ok"),
        ("DELETE FROM missing", "blocked"),
        ("SELECT 1; SELECT 2", "blocked"),
    ],
)
def test_g1_only_revises_compiler_errors(path, provider, initial, expected):
    client = provider({"sql": initial})
    result = prepare(SQLite(path), PRESETS["g1"], client, "m")("Totals?")
    assert result["initial_check"] == result["final_check"] == expected
    assert len(client.requests) == 1
    if expected != "ok":
        assert result["sql"] is None


def test_g1_one_revision_on_the_same_draft_as_d1(path, table, provider):
    bad = {"sql": f"SELECT lost FROM {table}"}
    client = provider(
        bad, {"sql": f"SELECT region FROM {table} WHERE region='ALBERTA'"}
    )
    result = prepare(SQLite(path), PRESETS["g1"], client, "m")("Which Alberta?")
    assert result["initial_check"] == "error" and result["final_check"] == "ok"
    assert len(client.requests) == 2 and result["rows"] == [("Alberta",)] * 2
    assert client.body()["previous_sql"] == bad["sql"]
    assert "lost" in client.body()["compiler_error"] and "Quebec" not in str(
        client.body()
    )
    baseline = provider(bad)
    prepare(SQLite(path), PRESETS["d1"], baseline, "m")("Which Alberta?")
    assert baseline.requests[0] == client.requests[0]
    again = provider(bad, bad)
    failed = prepare(SQLite(path), PRESETS["g1"], again, "m")("Which Alberta?")
    assert (
        len(again.requests) == 2
        and failed["sql"] is None
        and failed["final_check"] == "error"
    )


def test_focus_projection_and_fallback(make, table, provider):
    unused = ", ".join("extra_column_" + str(i) + " TEXT" for i in range(10))
    db = make(
        f"CREATE TABLE {table}(id INTEGER PRIMARY KEY, region TEXT, {unused}); INSERT INTO {table}(region) VALUES ('Colorado');"
    )
    client = provider(
        {f"c{i}": None for i in range(12)}, {"sql": f"SELECT region FROM {table}"}
    )
    ask = prepare(SQLite(db), PRESETS["focus-v1"], client, "m")
    result = ask("Which region?")
    assert (
        result["rows"] == [("Colorado",)]
        and result["schema_bytes"] < result["full_bytes"]
    )
    columns = json.loads(client.body()["schema"])["selected_tables"][table]["columns"]
    assert set(columns) == {"region", "id"}
    assert not ask("xyz")["focused"] and "extra_column_" in client.body()["schema"]


def test_composite_path_and_disconnected_fallback():
    from healthbench.components import focus
    from healthbench.adapters import columns

    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript("""
        CREATE TABLE people(a, b, surname, info, PRIMARY KEY(a,b));
        CREATE TABLE sites(id PRIMARY KEY, district, spare);
        CREATE TABLE visits(p,q,s REFERENCES sites(id),day,FOREIGN KEY(p,q) REFERENCES people);
        CREATE TABLE misc(salary);
        """)
        schema = focus.inspect(db, columns(db))
        spec = json.loads(focus.select(schema, "surname by district", None, {}))
        assert set(spec["selected_tables"]["visits"]["columns"]) == {"p", "q", "s"}
        assert ["visits", "people", [["p", "a"], ["q", "b"]]] in spec["foreign_keys"]
        assert not focus.select(schema, "surname and salary", None, {})
        db.execute("CREATE VIEW vw AS SELECT a FROM people")
        assert focus.inspect(db, columns(db)) is None


def test_confidence_exclusive_calibration_and_utility(path, table, provider):
    from evaluation.reliability import fit, reliability

    sql = f"SELECT region FROM {table}"
    preset = PRESETS["confidence-v1"]
    client = provider(GLOSSARY, {"sql": sql})
    ask = prepare(SQLite(path), preset, client, "m")
    with pytest.raises(ValueError, match="calibration"):
        ask("region?")
    assert len(client.requests) == 1  # one catalog, no question
    result = ask("region?", audit=True)
    assert result["initial_sql"] == sql and result["agreement"] == (2, 2)
    assert result["status"] == "abstained" and result["rows"] == []
    assert len(client.requests) == 4
    labels = [(str(i), "ok", (2, 2), True) for i in range(60)]
    with pytest.raises(ValueError, match="overlapping"):
        fit(labels, evaluation_families=["3"], threshold=0.90)
    calibration = fit(labels, evaluation_families=["heldout"], threshold=0.90)
    client = provider(GLOSSARY, {"sql": sql})
    accepted = prepare(SQLite(path), preset, client, "m", calibration=calibration)(
        "region?"
    )
    assert accepted["sql"] == sql and accepted["status"] == "executed"
    assert "initial_sql" not in accepted and "heldout" not in str(client.requests)
    for other in ["SELECT 1", "SELECT NULL"]:
        client = provider(GLOSSARY, {"sql": sql}, {"sql": other})
        result = prepare(SQLite(path), preset, client, "m", calibration=calibration)(
            "region?"
        )
        assert result["sql"] is None and result["agreement"] == (0, 0)
    for initial in ["SELECT NULL", "SELECT 1 WHERE 0"]:
        client = provider(GLOSSARY, {"sql": initial})
        result = prepare(SQLite(path), preset, client, "m", calibration=calibration)(
            "region?"
        )
        assert result["status"] == "abstained" and len(client.requests) == 2
    assert reliability(["hit", "wrong", "refused", "miss", "attempt"])["rs10"] == -360
