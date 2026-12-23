from contextlib import closing
import json
import sqlite3
from types import SimpleNamespace

import pytest


class Provider:
    """Answer in order and keep every request. The last answer repeats."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []
        self.chat = SimpleNamespace(completions=self)

    def create(self, **request):
        self.requests.append(request)
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        if isinstance(answer, dict):
            answer = json.dumps(answer)
        usage = dict(
            prompt_tokens=100,
            completion_tokens=10,
            prompt_tokens_details=dict(cached_tokens=0, cache_write_tokens=0),
        )
        return SimpleNamespace(
            id="r",
            model=request["model"],
            service_tier="default",
            usage=SimpleNamespace(model_dump=lambda: usage),
            choices=[
                SimpleNamespace(
                    finish_reason="stop", message=SimpleNamespace(content=answer)
                )
            ],
        )

    def body(self, i=-1):
        return json.loads(self.requests[i]["messages"][1]["content"])


@pytest.fixture
def provider():
    return Provider


# Two unrelated domains: nothing may depend on a hospital's names.
@pytest.fixture(params=["tickets", "admissions"])
def table(request):
    return request.param


@pytest.fixture
def make(tmp_path):
    def build(script, name="demo"):
        path = tmp_path / f"{name}.sqlite"
        with closing(sqlite3.connect(path)) as db:
            db.executescript(script)
        return path

    return build


@pytest.fixture
def path(make, table):
    return make(
        f"""CREATE TABLE {table}(region TEXT, opened DATE, amount REAL);
        INSERT INTO {table} VALUES ('Alberta','2020-01-01',NULL),
            ('Alberta','2020-01-02',NULL),('Quebec','2020-01-03',NULL);"""
    )


@pytest.fixture
def offline(monkeypatch):
    """Exact sets replace the published scorers, which need the downloaded data."""
    from evaluation import scorers

    monkeypatch.setattr(scorers, "query", lambda c, q: scorers.execute(c.db, q))
    monkeypatch.setattr(scorers, "equal", lambda c, a, b: set(a) == set(b))
    monkeypatch.setattr(scorers, "component_match", lambda a, b: None)
