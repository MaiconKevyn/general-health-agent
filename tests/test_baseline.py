import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from healthbench.agent import messages, predict
from healthbench.database import execute, schema
from healthbench.datasets import Case, load
from healthbench.evaluation import audit_case, equal, scorers
from healthbench.prepare import EHR, SPIDER, BIRD
from healthbench.run import freeze, generate, save
from healthbench.score import estimate_usd, evaluate, summary


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "test #1?.sqlite"
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript("""
        CREATE TABLE location(id INTEGER PRIMARY KEY, label TEXT);
        CREATE TABLE event(id INTEGER PRIMARY KEY, place INTEGER REFERENCES location(id));
        CREATE VIEW events AS SELECT id FROM event;
        CREATE INDEX by_place ON event(place);
        INSERT INTO location VALUES (1,'PRIVATE_VALUE');
        INSERT INTO event VALUES (1,1),(2,1);
        """)
    return path


def test_public_input(db):
    ddl = schema(db)
    assert all(
        name in ddl
        for name in ("location", "event", "events", "by_place", "REFERENCES")
    )
    assert "PRIVATE_VALUE" not in ddl
    msg = messages(ddl, "Count distinct places")
    assert json.loads(msg[1]["content"]) == {
        "question": "Count distinct places",
        "schema": ddl,
    }
    assert msg[0] == messages("CREATE TABLE x(a)", "Other question", "2020-01-01")[0]


def test_read(db):
    assert execute(db, "WITH t AS (SELECT * FROM events) SELECT count(*) FROM t") == [
        (2,)
    ]


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE event",
        "INSERT INTO event VALUES(3,1)",
        "CREATE TEMP TABLE t(y)",
        "DELETE FROM event RETURNING *",
        "PRAGMA query_only=off",
        "ATTACH DATABASE ':memory:' AS t",
        "SELECT 1; SELECT 2",
        "SELECT * FROM sqlite_master",
        "SELECT load_extension('a')",
        "-- no SQL",
    ],
)
def test_reject(db, sql):
    with pytest.raises((sqlite3.Error, ValueError)):
        execute(db, sql)
    assert execute(db, "SELECT count(*) FROM event") == [(2,)]


def test_timeout(db):
    with pytest.raises(sqlite3.OperationalError, match="interrupted"):
        execute(
            db,
            "WITH RECURSIVE t(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM t) SELECT max(x) FROM t",
            timeout=0.001,
        )


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ('{"sql":null}', None),
        ('{"sql":"SELECT 1"}', "SELECT 1"),
        ('{"sql":""}', "invalid"),
        ("", "invalid"),
    ],
)
def test_model(raw, expected):
    client = Mock()
    choice = SimpleNamespace(message=SimpleNamespace(content=raw), finish_reason="stop")
    client.chat.completions.create.return_value = SimpleNamespace(
        choices=[choice], model="demo", usage=None, service_tier="default", id="a"
    )
    pred = predict(client, "demo", "ddl", "hello")
    assert pred.get("sql", "invalid") == expected
    assert client.chat.completions.create.call_count == 1


def test_abstention_distinct_from_failure(db):
    case = Case("ehrsql", "x", db, "q", None)
    ans = Case("ehrsql", "y", db, "q", "SELECT 1")
    base = {"elapsed_s": 1, "usage": {}, "tier": "default", "model": "test"}
    good = evaluate(case, dict(base, sql=None))
    bad = evaluate(case, dict(base, invalid=True))
    missed = evaluate(ans, dict(base, sql=None))
    assert good["correct"] and not bad["correct"] and not missed["correct"]
    assert summary([good, bad, missed])["rs10"] == -300


def test_budget():
    p = {
        "model": "gpt-6-luna",
        "tier": "default",
        "usage": {
            "prompt_tokens": 1000,
            "completion_tokens": 100,
            "prompt_tokens_details": {"cached_tokens": 200, "cache_write_tokens": 100},
        },
    }
    assert estimate_usd(p) == pytest.approx((70 + 2 + 12.5 + 50) / 1e6)
    assert estimate_usd(dict(p, model="other")) is None


def test_freeze(tmp_path):
    path = tmp_path / "meta.json"
    freeze(path, {"a": 1})
    freeze(path, {"a": 1})
    with pytest.raises(ValueError):
        freeze(path, {"a": 2})


def test_resumption_and_separation(db, tmp_path, monkeypatch):
    for path in ("audit", "dataset"):
        save(tmp_path / f"{path}.json", {})
    cases = [
        Case("bird", str(i), db, "Q", "SECRET_SQL", evidence="SECRET_HINT")
        for i in range(4)
    ]
    mock = Mock(return_value={"sql": "SELECT 1"})
    monkeypatch.setattr("healthbench.run.predict", mock)
    monkeypatch.setattr("healthbench.run.OpenAI", lambda **kw: closing(Mock()))

    def run():
        generate(tmp_path, cases, "model", "fake", 2, False)

    run()
    assert mock.call_count == 4
    assert "SECRET" not in repr(mock.call_args_list)
    run()
    assert mock.call_count == 4
    (tmp_path / "predictions/bird-1.json").unlink()
    run()
    assert mock.call_count == 5
    with pytest.raises(ValueError):
        generate(tmp_path, cases, "model", "fake", 2, True)


@pytest.mark.integration
@pytest.mark.skipif(
    not all(p.exists() for p in (EHR, BIRD, SPIDER)), reason="run healthbench.prepare"
)
def test_real_data():
    scorers()
    s, b, e = [load(name) for name in ("spider", "bird", "ehrsql")]
    assert [len(items) for items in (s, b, e)] == [1034, 500, 1163]
    assert sum(q.gold is None for q in e) == 232
    for c in [
        s[0],
        b[0],
        e[0],
        e[-1],
        next(q for q in e if "current_time" in (q.gold or "")),
    ]:
        result = audit_case(c)
        assert "error" not in result and "mismatch" not in result
    assert equal(b[0], [(1,), (1,)], [(1,)])
    assert not equal(s[0], [(1,), (1,)], [(1,)])
    assert not equal(s[2], [(1,), (2,)], [(2,), (1,)])
    assert equal(s[0], [(2, 1)], [(1, 2)])
    assert equal(e[0], [(1.00101,)], [(1.00102,)])


def test_generic_ask(db, monkeypatch):
    from healthbench.ask import ask

    monkeypatch.setattr(
        "healthbench.ask.predict", lambda *args: {"sql": "SELECT COUNT(*) FROM event"}
    )
    assert ask(None, "mock", db, "Quantos eventos?")["rows"] == [(2,)]
    monkeypatch.setattr("healthbench.ask.predict", lambda *args: {"sql": None})
    assert ask(None, "mock", db, "unknown")["status"] == "abstained"


@pytest.mark.integration
@pytest.mark.skipif(not EHR.exists(), reason="run healthbench.prepare")
def test_distinguish_instance_and_suite(db, tmp_path):
    from healthbench.spider_suite import match

    case = Case("spider", "0", db, "Count events", "SELECT count(*) FROM event")
    other = tmp_path / "alternate.sqlite"
    with closing(sqlite3.connect(other)) as conn:
        conn.executescript(
            "CREATE TABLE event(id PRIMARY KEY); INSERT INTO event VALUES(1);"
        )
    assert match(case, "SELECT 2", [db])
    assert not match(case, "SELECT 2", [db, other])
    assert match(case, "SELECT COUNT(id) FROM event", [db, other])


@pytest.mark.integration
@pytest.mark.skipif(not EHR.exists(), reason="run healthbench.prepare")
def test_ehr_official(tmp_path):
    from healthbench.score import evaluate_all
    from healthbench.run import validate
    from healthbench.prepare import digest

    items = load("ehrsql")
    cases = [items[0], items[1], items[2], next(c for c in items if c.gold is None)]
    validate(tmp_path, cases)
    save(
        tmp_path / "config.json",
        {name: digest(tmp_path / f"{name}.json") for name in ("dataset", "audit")},
    )
    (tmp_path / "predictions").mkdir()
    with pytest.raises(ValueError, match="Incomplete run"):
        evaluate_all(tmp_path, 2)
    for c, sql in zip(
        cases, [items[0].gold, "SELECT 'wrong'", None, None], strict=True
    ):
        save(
            tmp_path / "predictions" / f"{c.key}.json",
            dict(key=c.key, sql=sql, elapsed_s=1, usage={}, model="fake", tier="test"),
        )
    stats = evaluate_all(tmp_path, 2)["datasets"]["ehrsql"]
    assert stats["rs0"] == 50 and stats["rs10"] == -200
    assert stats["correct_sql"] == 1 and stats["correct"] == 2


@pytest.mark.integration
@pytest.mark.skipif(not SPIDER.exists(), reason="run healthbench.prepare")
def test_offline_report_escapes_user_content(tmp_path):
    from healthbench.score import evaluate_all
    from healthbench.run import validate
    from healthbench.prepare import digest
    from healthbench.report import report

    c = load("spider")[0]
    validate(tmp_path, [c])
    cfg = {name: digest(tmp_path / f"{name}.json") for name in ("dataset", "audit")}
    save(tmp_path / "config.json", dict(cfg, model="mock", evidence=False))
    (tmp_path / "predictions").mkdir()
    path = tmp_path / "predictions" / f"{c.key}.json"
    save(
        path,
        dict(
            key=c.key,
            sql="SELECT '</script><script>unknown()'",
            elapsed_s=1,
            usage={},
            model="fake",
            tier="test",
            response_id="NEVER_EMBED",
        ),
    )
    evaluate_all(tmp_path, 1)
    report(tmp_path)
    document = (tmp_path / "report.html").read_text()
    assert "<script>unknown()" not in document and "NEVER_EMBED" not in document
    assert "unknown()" in document
    save(path, {"sql": None})
    with pytest.raises(ValueError, match="changed"):
        report(tmp_path)
