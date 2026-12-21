"""No network, provider, or private benchmark files are needed here."""

from decimal import Decimal
import json
import time
from types import SimpleNamespace

import pytest

from healthbench.run import read, save
from research import hf_job as job, hf_matrix as m, hf_samples as s


def fake_root(root, n=2):
    body = s.request("c3", "SQLite", "CREATE TABLE t (x INT);", "Which? ", None, None)
    items = [m.Item("spider", "c3", i, s.stamp(body), 40) for i in range(n)]
    (root / "requests" / "spider").mkdir(parents=True)
    for x in items:
        save(x.path(root / "requests"), dict(payload=json.dumps(body)))
    save(root / "inputs.json", {})
    folder = m.configure(root, items, s.MODEL, s.REVISION, 8192)
    return folder, items


def response(content='{"sql":"SELECT 1"}', stop="stop"):
    return dict(
        model=s.MODEL,
        usage=dict(prompt_tokens=40, completion_tokens=8),
        choices=[dict(finish_reason=stop, message=dict(content=content))],
    )


class Stub:
    def __init__(self):
        self.sent = []

    def post(self, url, json):
        self.sent.append(json)
        return SimpleNamespace(status_code=200, json=response)


def test_recover_and_reject_edits(tmp_path):
    folder, items = fake_root(tmp_path)
    client = Stub()

    def send(x):
        job.complete(
            client,
            "https://invalid.example",
            tmp_path,
            folder,
            read(folder / "config.json"),
            x,
        )

    send(items[0])
    missing = [x for x in items if m.checkpoint(folder, x, "responses") is None]
    assert missing == items[1:]
    job.collect(folder, items, missing, send, time.monotonic() + 10)
    assert len(client.sent) == 2
    assert m.report(folder, items)["generated"] == 2
    assert set(client.sent[0]) == {
        "messages",
        "model",
        "response_format",
        "temperature",
        "seed",
        "max_tokens",
        "stream",
    }
    path = items[0].path(folder / "responses")
    row = read(path)
    row["value"]["sql"] = "SELECT 2"
    save(path, row)
    with pytest.raises(ValueError, match="Misaligned"):
        m.checkpoint(folder, items[0], "responses")


def test_pairing_summary(tmp_path):
    folder, items = fake_root(tmp_path)

    def add(x, correct):
        pred = m.predict(response(), x.payload(tmp_path), 0.2)
        m.persist(folder, x, "responses", pred)
        good = dict(answerable=True, status="correct_sql", cm=1)
        bad = dict(answerable=True, status="wrong_result", cm=0)
        m.persist(
            folder,
            x,
            "scores",
            dict(c3=good if correct else bad, d1=bad if correct else good),
        )

    add(items[0], True)
    assert "ex_pct" not in m.report(folder, items)["matrix"][0]
    add(items[1], False)
    m.export(folder, items)
    raw, validated = read(folder / "progress.json")["matrix"]
    assert raw["ex_pct"] == validated["ex_pct"] == 50
    assert raw["gains"] == raw["losses"] == 1
    assert raw["prompt_tokens"] == 80 and "prompt_tokens" not in validated
    assert len((folder / "matrix.csv").read_text().splitlines()) == 3


@pytest.mark.parametrize(
    "matrix,count", [("ef", 6100), ("d1-ef", 6700), ("all", 10300)]
)
def test_scopes(matrix, count):
    assert sum(len(s.arms(d, matrix)) * 100 for d in s.DATASETS) == count
    for name in s.DATASETS:
        assert ("f6" in s.arms(name, matrix)) == (name == "sihrd9")
        assert "d1" not in s.arms(name, matrix)


@pytest.mark.parametrize("arm", [*s.BASES, *s.qwen_ef.ARMS])
def test_boundaries(arm):
    sql = s.request(
        arm, "SQLite", "CREATE TABLE z (value INT);", "Summarize", None, {"x": 1}
    )
    duck = s.request(
        arm, "DuckDB", "CREATE TABLE y (cost INT);", "Count", "2030", {"x": 2}
    )
    assert "SQLite" in sql["messages"][0]["content"]
    assert (
        "DuckDB" in duck["messages"][0]["content"]
        and "SQLite" not in duck["messages"][0]["content"]
    )
    payload = json.loads(duck["messages"][1]["content"])
    assert set(payload) == {"schema", "question", "reference_time"} | (
        {"evidence"} if arm != "a" else set()
    )
    assert "id" not in payload and "gold" not in payload
    assert sql["response_format"] == duck["response_format"]
    obj = dict.fromkeys(duck["response_format"]["json_schema"]["schema"]["required"])
    pred = m.predict(response(json.dumps(obj)), duck, 1)
    assert pred["sql"] is None and not pred.get("invalid")
    assert m.predict(response(json.dumps(obj), "length"), duck, 1)["invalid"]


def test_config_guard(tmp_path):
    folder, items = fake_root(tmp_path)
    assert m.model_folder(tmp_path, s.MODEL, "1" * 40, 8192) != folder
    assert m.model_folder(tmp_path, "x/y", s.REVISION, 8192) != folder
    with pytest.raises(ValueError, match="revision"):
        m.model_folder(tmp_path, s.MODEL, "main", 8192)
    with pytest.raises(ValueError, match="context"):
        m.configure(tmp_path, items, s.MODEL, s.REVISION, 1500)
    save(tmp_path / "inputs.json", dict(changed=True))
    with pytest.raises(ValueError, match="differs"):
        m.configure(tmp_path, items, s.MODEL, s.REVISION, 8192)


def test_deadline_and_budget():
    assert job.minutes(Decimal("4.80")) == 158
    with pytest.raises(ValueError):
        job.minutes(Decimal("0"))
    job.collect(
        None, [1], [1], lambda _: pytest.fail("deadline exceeded"), time.monotonic() - 1
    )


def test_provider_error_is_pending(tmp_path):
    folder, items = fake_root(tmp_path)
    client = SimpleNamespace(post=lambda *a, **kw: SimpleNamespace(status_code=503))
    with pytest.raises(RuntimeError, match="503"):
        job.complete(
            client, "unused", tmp_path, folder, read(folder / "config.json"), items[0]
        )
    assert m.report(folder, items)["generated"] == 0
    x = items[0]
    save(x.path(tmp_path / "requests"), dict(payload="{}"))
    with pytest.raises(ValueError, match="Changed prompt"):
        x.payload(tmp_path)


def test_parallel_resume_and_two_models(tmp_path):
    folder, items = fake_root(tmp_path, 30)
    client = Stub()
    config = read(folder / "config.json")

    def send(x):
        job.complete(client, "unused", tmp_path, folder, config, x)

    job.collect(folder, items, items, send, time.monotonic() + 60)
    m.export(folder, items)
    assert len(client.sent) == 30
    assert all(m.checkpoint(folder, x, "responses") for x in items)
    other = m.configure(tmp_path, items, "other/version", "1" * 40, 8192)
    m.export(other, items)
    assert m.report(other, items)["generated"] == 0
    csv = (tmp_path / "models/comparison.csv").read_text()
    assert csv.count(s.MODEL) == 2 and csv.count("other/version") == 2


def test_cannot_mix_model_checkpoints(tmp_path):
    folder, items = fake_root(tmp_path)
    other = m.configure(tmp_path, items, "other/version", "1" * 40, 8192)
    x = items[0]
    m.persist(folder, x, "responses", m.predict(response(), x.payload(tmp_path), 0.1))
    x.path(other / "responses").write_bytes(x.path(folder / "responses").read_bytes())
    with pytest.raises(ValueError, match="Misaligned"):
        m.checkpoint(other, x, "responses")


def test_schedule_order_and_manifest_drift(tmp_path):
    cfg = dict(
        selection=m.digest(s.sample_sets.STUDY / "samples.json"),
        matrix="d1-ef",
        sources={},
        tokenizer={},
        datasets={},
    )
    for name in s.DATASETS:
        folder = tmp_path / "requests" / name
        folder.mkdir(parents=True)
        path = folder / "manifest.json"
        save(
            path,
            dict(
                items=[
                    dict(offset=i, arm=a, tokens=100, digest="sample")
                    for a in s.arms(name, "d1-ef")
                    for i in range(100)
                ]
            ),
        )
        cfg["datasets"][name] = m.digest(path)
    save(tmp_path / "inputs.json", cfg)
    schedule = m.schedule(tmp_path)
    assert len(set(schedule)) == 6700
    assert {x.offset for x in schedule[:67]} == {0}
    assert {x.dataset for x in schedule[:67]} == set(s.DATASETS)
    assert m.schedule(tmp_path) == schedule
    save(path, {})
    with pytest.raises(ValueError, match="manifest"):
        m.schedule(tmp_path)
