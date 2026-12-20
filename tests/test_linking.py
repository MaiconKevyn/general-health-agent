import json
import sqlite3
from contextlib import closing
from unittest.mock import Mock

import pytest

from healthbench.ask import ask
from healthbench.comparison import compare
from healthbench.datasets import Case
from healthbench.linking.catalog import Category, DatabaseCatalog
from healthbench.linking.context import ContextBuilder
from healthbench.linking.linker import ValueLinker
from healthbench.linking.profiler import DataProfiler
from healthbench.run import generate, read, save


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "links #1.sqlite"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
        CREATE TABLE "data""set"(
            keycode TEXT PRIMARY KEY, "new""field" TEXT COLLATE NOCASE,
            fullName TEXT, note TEXT, sender TEXT, patient_id TEXT, grade TEXT,
            opaque TEXT, filler TEXT, measure REAL
        );
        INSERT INTO "data""set" VALUES
            ('p1','São Paulo','PRIVATE','PRIVATE','a@b','p1','A','alpha',null,0),
            ('p2','SÃO PAULO','PRIVATE','PRIVATE','a@b','p2','B','beta',null,5);
        CREATE VIEW broken AS SELECT missing FROM absent;
        """)
        conn.execute(
            'UPDATE "data""set" SET opaque=? WHERE keycode=?', ("x" * 97, "p1")
        )
        conn.commit()
    return path


def test_catalog(db):
    catalog = DataProfiler().profile(db)
    assert {c.column for c in catalog.categories} == {'new"field', "grade"}
    assert "PRIVATE" not in catalog.model_dump_json()
    assert ContextBuilder.from_database(db).build("sao paulo") == {
        "candidate_database_values": [
            {
                "table": 'data"set',
                "column": 'new"field',
                "values": ["SÃO PAULO", "São Paulo"],
            }
        ]
    }


def test_reject_whole_high_cardinality_column(db):
    profiler = DataProfiler()
    profiler.max_values = 1
    assert not profiler.profile(db).categories


def test_domains_and_fallback(db):
    builder = ContextBuilder.from_database(db)
    assert builder.build("how many grades?", "source") == {
        "candidate_database_values": [
            {"table": 'data"set', "column": "grade", "values": ["A", "B"]}
        ],
        "external_evidence": "source",
    }
    assert builder.build("How many rows?") is None
    assert builder.build("How many rows?", "hint") == "hint"
    assert builder.build("A report") is None


def test_match_boundaries_order_limit():
    catalog = DatabaseCatalog(
        categories=[
            Category(
                table="t", column=str(i), values=["art" if i < 9 else "modern art"]
            )
            for i in range(10)
        ]
    )
    linker = ValueLinker(catalog)
    assert not linker.resolve("part")
    results = linker.resolve("a MODERN-art museum")
    assert len(results) == 8 and results[0].values == ("modern art",)


def test_benchmark_b_isolation(db, tmp_path, monkeypatch):
    for name in ("dataset", "audit"):
        save(tmp_path / f"{name}.json", {})
    cases = [
        Case(
            "bird",
            str(i),
            db,
            "where is sao paulo?",
            "SECRET_SQL",
            evidence="SECRET_HINT",
        )
        for i in range(3)
    ]
    mock = Mock(side_effect=lambda *args: {"sql": "SELECT 1"})
    monkeypatch.setattr("healthbench.run.predict", mock)
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kwargs: closing(Mock()))
    profiler = Mock(side_effect=DataProfiler().profile)
    monkeypatch.setattr(DataProfiler, "profile", profiler)
    for _ in range(2):
        generate(tmp_path, cases, "model", "fake", 2, False, "b")
    assert profiler.call_count == 1
    assert mock.call_count == 3
    args = repr(mock.call_args_list)
    assert "São Paulo" in args and "SECRET" not in args and "PRIVATE" not in args
    pred = read(tmp_path / "predictions/bird-0.json")
    assert pred["linked_columns"] == 1 and "São Paulo" not in repr(pred)
    with pytest.raises(ValueError, match="differs"):
        generate(tmp_path, cases, "model", "fake", 2, False, "a")


def test_ask(db):
    client = Mock()
    reply = client.chat.completions.create.return_value
    choice = Mock(finish_reason="stop")
    choice.message.content = json.dumps({"sql": 'SELECT COUNT(*) FROM "data""set"'})
    reply.choices = [choice]
    assert ask(client, "demo", db, "sao paulo", variant="b")["rows"] == [(2,)]
    client.chat.completions.create.assert_called_once()
    assert "São Paulo" in repr(client.chat.completions.create.call_args)


def test_comparison(tmp_path):
    protocol = dict(
        dataset="v1", audit="audit", model="m", agent="fn", sdk="sdk", evidence=False
    )
    a = dict(
        protocol=protocol,
        scorer_sha256="score",
        prediction_sha256="a",
        datasets={"d": {"status": {"wrong_result": 1, "correct_abstention": 1}}},
    )
    b = dict(
        a,
        protocol=dict(protocol, variant="b"),
        prediction_sha256="b",
        datasets={"d": {"status": {"correct_sql": 1, "unanswerable_attempt": 1}}},
    )
    av = [
        dict(
            dataset="d",
            db="db",
            key="d-0",
            answerable="True",
            correct="False",
            status="wrong_result",
            sql="q",
        ),
        dict(
            dataset="d",
            db="db",
            key="d-1",
            answerable="False",
            correct="True",
            status="correct_abstention",
            sql=None,
        ),
    ]
    bv = [
        dict(av[0], correct="True", status="correct_sql", linked_columns=1),
        dict(av[1], correct="False", status="unanswerable_attempt", linked_columns=0),
    ]
    stats = compare(tmp_path, (a, av), (b, bv))["d"]
    assert stats["all"]["delta_pp"] == 0
    assert stats["linked_answerable"]["gained"] == stats["unanswerable"]["lost"] == 1
    assert stats["unlinked_answerable"]["delta_pp"] is None
    with pytest.raises(ValueError, match="Misaligned"):
        compare(tmp_path, (a, av), (b, bv[::-1]))
    b["protocol"]["evidence"] = True
    with pytest.raises(ValueError, match="evidence"):
        compare(tmp_path, (a, av), (b, bv))


@pytest.mark.integration
def test_paired_report(tmp_path, monkeypatch):
    from healthbench.datasets import load
    from healthbench.prepare import SPIDER
    from healthbench.run import validate
    from healthbench.score import evaluate_all
    from healthbench.report import report

    if not SPIDER.exists():
        pytest.skip("run healthbench.prepare")
    cases = load("spider")[:2]
    old, new = tmp_path / "a", tmp_path / "b"
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kwargs: closing(Mock()))
    for folder, variant, answer in [(old, "a", 0), (new, "b", 1)]:
        folder.mkdir()
        validate(folder, cases)
        sqls = {
            case.question: case.gold if index == answer else "SELECT -999"
            for index, case in enumerate(cases)
        }

        def fake(client, model, ddl, question, clock, hint, queries=sqls):
            return dict(
                sql=queries[question], elapsed_s=1, usage={}, model="fake", tier="test"
            )

        monkeypatch.setattr("healthbench.run.predict", fake)
        generate(folder, cases, "fake", "unused", 1, False, variant)
        evaluate_all(folder, 1)
    report(new, old)
    paired = read(new / "comparison.json")["datasets"]["spider"]["answerable"]
    assert paired["lost"] == paired["gained"] == 1
    assert len((new / "comparison.csv").read_text().splitlines()) == 3
    assert '"sql_a":' in (new / "report.html").read_text()
    save(old / "predictions/spider-0.json", dict(sql=None))
    with pytest.raises(ValueError, match="changed"):
        report(new, old)
