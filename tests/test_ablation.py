from argparse import Namespace
from collections import Counter
import json
import sqlite3
import subprocess
import sys
import threading
from types import SimpleNamespace

import pytest

from ablation import report, run
from ablation.journal import Budget, Client, fingerprint, journal, price
from evaluation import datasets
from evaluation.datasets import Case


@pytest.fixture
def args(tmp_path, path, table, monkeypatch, offline):
    items = [
        Case("bird", str(i), path, f"How many {i}?", f"SELECT COUNT(*) FROM {table}")
        for i in range(3)
    ]
    monkeypatch.setattr(datasets, "load", lambda *a: items)
    monkeypatch.setattr(datasets, "dictionaries", lambda *a: lambda db: {})
    return Namespace(
        model=run.MODEL,
        scope="full",
        datasets=["bird"],
        configs=["d1", "h10_nodoc", "cpt_noground"],
        source=None,
        db=None,
        out=tmp_path / "run",
        workers=3,
        max_usd=1,
        name="demo",
        protocol="docs/decisoes.md",
    )


def test_generate_resume_score_and_publish(
    args, table, provider, monkeypatch, tmp_path
):
    glossary = {"c0": "Sales territory", "c1": None, "c2": None}
    remote = provider(glossary, {"sql": f"SELECT COUNT(*) FROM {table}"})
    # The shared induction may run after the first draft, so answer by request type.
    create = remote.create

    def answer(**request):
        name = request["response_format"]["json_schema"]["name"]
        remote.answers = [
            glossary if name == "glossary" else {"sql": f"SELECT COUNT(*) FROM {table}"}
        ]
        return create(**request)

    remote.create = answer
    monkeypatch.setattr(run, "provider", lambda model: run.nullcontext(remote))
    run.generate(args)
    # No question matched the catalog, so the three configurations share one draft.
    assert len(remote.requests) == 1 + 3
    run.generate(args)
    assert len(remote.requests) == 4
    run.score(args)
    results = tmp_path / "results"
    (results / "outcomes").mkdir(parents=True)
    (results / "runs.csv").write_text(
        "run,date,model,scope,configs,calls,usd,sqlite,protocol\n"
    )
    monkeypatch.setattr(report, "RESULTS", results)
    run.publish(args)
    text = (results / "outcomes/demo.csv").read_text()
    assert "SELECT" not in text and "How many" not in text
    rows = report.read(results / "outcomes/demo.csv")
    assert len(rows) == 9 and all(r["correct"] == "1" for r in rows)
    (entry,) = report.read(results / "runs.csv")
    assert entry["calls"] == "4" and entry["sqlite"]
    with pytest.raises(SystemExit):
        run.publish(args)
    args.configs = ["d1"]
    with pytest.raises(ValueError, match="Changed config"):
        run.generate(args)


def test_identical_queries_share_one_score(
    args, table, provider, monkeypatch, tmp_path
):
    args.configs, args.datasets = ["d1", "c3"], ["bird"]
    sql = {"sql": f"SELECT COUNT(*) FROM {table}"}
    monkeypatch.setattr(run, "provider", lambda model: run.nullcontext(provider(sql)))
    run.generate(args)
    run.score(args)
    with journal(args.out) as log:
        # Scores recorded before this rule may disagree at the time limit.
        late = dict(log.get("score", "bird/0/c3"), status="sql_error", correct=False)
        with log.db:
            log.db.execute(
                "UPDATE events SET payload=? WHERE kind='score' AND key='bird/0/c3'",
                (json.dumps(late),),
            )
    (tmp_path / "outcomes").mkdir()
    (tmp_path / "runs.csv").write_text(
        "run,date,model,scope,configs,calls,usd,sqlite,protocol\n"
    )
    monkeypatch.setattr(report, "RESULTS", tmp_path)
    run.publish(args)
    rows = report.read(tmp_path / "outcomes/demo.csv")
    assert len(rows) == 6 and all(r["correct"] == "1" for r in rows)


def test_reuse_needs_the_same_request_and_question(
    args, table, provider, monkeypatch, tmp_path
):
    """Only the identical candidate draft is free. A changed request is paid again."""
    args.configs = ["d1"]
    sql = {"sql": f"SELECT COUNT(*) FROM {table}"}
    remote = provider(sql)
    monkeypatch.setattr(run, "provider", lambda model: run.nullcontext(remote))
    run.generate(args)
    old = tmp_path / "old"
    old.mkdir()
    db = sqlite3.connect(old / "journal.sqlite")
    db.execute(
        "CREATE TABLE events(kind, key, context, payload, PRIMARY KEY(kind,key))"
    )

    def put(kind, key, payload, context=""):
        db.execute(
            "INSERT INTO events VALUES (?,?,?,?)",
            (kind, key, context, json.dumps(payload)),
        )

    put("config", "r1", {"arms": ["h10"]})
    identity = fingerprint({"arms": ["h10"]})
    with journal(args.out) as log:
        answers = {k.split("/")[1]: r for k, r in log.all("call")}
    status = dict(answerable=True, correct=True, status="correct_sql")
    for request in remote.requests:
        n = next(n for n in "012" if f"How many {n}?" in json.dumps(request))
        changed = dict(request, seed=1) if n == "2" else request
        put("intent", f"bird/{n}/h10/0", 0, fingerprint([identity, changed]))
        put("call", f"bird/{n}/h10/0", answers[n])
        put("prediction", f"bird/{n}/h10", {"final": sql | {"invalid": False}})
        if n != "1":
            put("score", f"bird/{n}/h10", status | {"kept": True})
    db.commit()
    before = len(remote.requests)
    args.reuse, args.out = old, tmp_path / "new"
    run.generate(args)
    assert len(remote.requests) == before + 1
    with journal(args.out) as log:
        assert {r["source"] for _, r in log.all("reused")} == {
            "bird/0/h10/0",
            "bird/1/h10/0",
        }
    with pytest.raises(SystemExit, match="no score: bird/1"):
        run.score(args)
    put("score", "bird/1/h10", status)
    db.commit()
    run.score(args)
    with journal(args.out) as log:
        assert log.get("score", "bird/0/d1")["kept"]
        assert log.get("score", "bird/0/d1")["refused"] is False
    args.reuse = None
    with pytest.raises(ValueError, match="Changed config"):
        run.generate(args)
    # Descriptions must also come from the earlier run. Never pay for them again.
    args.reuse, args.out = old, tmp_path / "strict"
    args.configs, args.model = ["h10_nodoc"], "simulation"
    before = len(remote.requests)
    monkeypatch.setattr(run, "provider", lambda model: run.nullcontext())
    with pytest.raises(ValueError, match="No earlier answer"):
        run.generate(args)
    assert len(remote.requests) == before


def test_each_query_runs_once_per_question_and_outside_the_gate():
    gate, ran = threading.Lock(), []

    def execute(sql):
        ran.append((sql, gate.locked()))
        if sql == "bad":
            raise ValueError("Failed")
        return [(1,)]

    for dialect, locked in (("SQLite", False), ("DuckDB", True)):
        ran.clear()
        executor = run.Executor(gate)
        db = executor.wrap(SimpleNamespace(dialect=dialect, execute=execute))
        for _ in range(2):
            executor.reset()
            with gate:
                assert db.execute("good") == db.execute("good") == [(1,)]
                for _ in range(2):
                    with pytest.raises(ValueError, match="Failed"):
                        db.execute("bad")
                assert gate.locked()
        assert ran == [("good", locked), ("bad", locked)] * 2


def test_scores_wait_for_every_answer(args):
    with journal(args.out) as log:
        log.freeze("config", "run", run.config(args))
    with pytest.raises(SystemExit, match="Incomplete"):
        run.score(args)


def request(text="q"):
    return dict(
        model=run.MODEL,
        store=False,
        messages=[dict(content=text)],
        response_format=dict(json_schema=dict(name="query_plan")),
    )


def test_budget_and_unconfirmed_requests(tmp_path, provider):
    with journal(tmp_path) as log:
        remote = provider({"sql": None})
        poor = Client(log, remote, 0.01)
        with poor.gate, pytest.raises(Budget):
            poor.create("a", request())
        assert not remote.requests
        client = Client(log, remote, 1)
        with client.gate:
            client.create("a", request())
            client.create("a", request())
        assert len(remote.requests) == 1 and client.spent > 0

        def fail(**_):
            raise TimeoutError

        remote.create = fail
        with client.gate, pytest.raises(TimeoutError):
            client.create("a", request("other"))
        with client.gate, pytest.raises(RuntimeError, match="no confirmed answer"):
            client.create("a", request("other"))
        assert client.transit == 0


def test_price():
    usage = dict(
        prompt_tokens=1_000,
        completion_tokens=1_000,
        prompt_tokens_details=dict(cached_tokens=500, cache_write_tokens=0),
    )
    record = dict(model=run.MODEL, tier="default", usage=usage)
    assert price(record) == pytest.approx((500 * 0.1 + 500 * 0.01 + 1000 * 0.5) / 1e6)
    assert price(record | dict(tier="flex")) is None
    assert price(record | dict(usage={})) is None


def test_real_generation_needs_a_budget(tmp_path):
    base = ["generate", "--configs", "d1", "--datasets", "bird", "--out", str(tmp_path)]
    with pytest.raises(SystemExit):
        run.main([*base, "--model", run.MODEL])


def outcomes(config, correct, answerable=1, dataset="ehrsql"):
    for q, ok in enumerate(correct):
        yield dict(
            dataset=dataset,
            question=str(q),
            config=config,
            answerable=str(answerable),
            correct=str(ok),
        )


def test_pairs_and_roles():
    rows = [*outcomes("h10", [1, 1, 0, 0]), *outcomes("h8", [1, 0, 1, 0])]
    r = report.Run("x", rows)
    a, b, ex, refusals = r.pair("ehrsql", "h10_nodoc", "h8")
    assert (a, b, refusals) == ("h10", "h8", {})
    assert Counter(ex.values()) == {(1, 1): 1, (1, 0): 1, (0, 1): 1, (0, 0): 1}
    assert r.pair("ehrsql", "h10", "d1") is None
    with pytest.raises(ValueError, match="Different questions"):
        report.Run("x", rows[:-1]).pair("ehrsql", "h10", "h8")


def test_mean_resamples_whole_families():
    point, low, high = report.mean_effect([[(1, 1)] * 4, [(0, 1)] * 4], draws=50)
    assert (point, low, high) == (50, 50, 50)


def test_published_tables_are_current():
    done = subprocess.run(
        [sys.executable, "-S", "-m", "ablation.report"],
        cwd=report.ROOT,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr


def test_public_outcomes_have_no_text():
    allowed = {
        "dataset",
        "question",
        "config",
        "answerable",
        "status",
        "correct",
        "refused",
        "family",
    }
    for path in (report.RESULTS / "outcomes").glob("*.csv"):
        rows = report.read(path)
        assert set(rows[0]) <= allowed
        assert all(r["question"].isdigit() for r in rows)
        assert not json.dumps(sorted({r["status"] for r in rows})).count(" SELECT")
