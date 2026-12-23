from contextlib import closing
import json
import sqlite3

import pytest

from healthbench.adapters.sqlite import SQLite
from healthbench.agent import Agent, Knowledge, prepare
from healthbench.config import PRESETS, Config

GLOSSARY = {"c0": "Sales territory", "c1": "Registration date", "c2": None}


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
