"""One private, append-only file per collection. Paid answers are never requested twice."""

from contextlib import closing, contextmanager
import fcntl
from hashlib import sha256
import json
import sqlite3
import threading
import time
from types import SimpleNamespace


def encode(value):
    # Preserve insertion order. It is part of the request.
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return sha256(encode(value).encode()).hexdigest()


def price(record):
    """GPT-6 Luna, standard tier, USD per million tokens. None when unknown."""
    if record["model"] != "gpt-6-luna" or record["tier"] not in ("default", "standard"):
        return None
    usage = record["usage"]
    details = usage.get("prompt_tokens_details") or {}
    cached, written = details.get("cached_tokens"), details.get("cache_write_tokens")
    long = (details.get("cache_write_tokens_details") or {}).get("ttl_12h_tokens", 0)
    inputs, outputs = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if None in (inputs, outputs, cached, written, long):
        return None
    counts = (inputs - cached - written, cached, written - long, long, outputs)
    if min(counts) < 0:
        return None
    rates = (
        (0.10, 0.01, 0.125, 0.25, 0.50)
        if inputs <= 272000
        else (0.20, 0.02, 0.25, 0.50, 0.75)
    )
    return sum(n * r for n, r in zip(counts, rates, strict=True)) / 1e6


class Budget(Exception):
    """Safe stop before a new request."""


class Journal:
    def __init__(self, db):
        self.db = db
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute(
            "CREATE TABLE IF NOT EXISTS events("
            "kind TEXT, key TEXT, payload TEXT, PRIMARY KEY(kind,key))"
        )

    def get(self, kind, key):
        row = self.db.execute(
            "SELECT payload FROM events WHERE kind=? AND key=?", (kind, key)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, kind, key, value):
        with self.db:
            self.db.execute(
                "INSERT INTO events VALUES (?,?,?)", (kind, key, encode(value))
            )
        return value

    def freeze(self, kind, key, value):
        old = self.get(kind, key)
        if old is None:
            return self.put(kind, key, value)
        if old != json.loads(encode(value)):
            raise ValueError(f"Changed {kind}. Use a new folder.")
        return old

    def all(self, kind):
        for key, payload in self.db.execute(
            "SELECT key,payload FROM events WHERE kind=? ORDER BY key", (kind,)
        ):
            yield key, json.loads(payload)

    def count(self, kind):
        return self.db.execute(
            "SELECT count(*) FROM events WHERE kind=?", (kind,)
        ).fetchone()[0]


@contextmanager
def journal(folder):
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / "writer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = folder / "journal.sqlite"
        with closing(sqlite3.connect(path, check_same_thread=False)) as db:
            yield Journal(db)


def simulated(request):
    """A syntactically valid answer that exercises the decoders without a provider."""
    props = request["response_format"]["json_schema"]["schema"]["properties"]
    values = {k: "sample field" for k in props}
    if "sql" in props:
        values = {"sql": "SELECT 1 AS value"}
    return dict(
        content=encode(values),
        finish="stop",
        model=request["model"],
        tier="offline",
        usage={},
        id="simulation",
    )


def response(record):
    message = SimpleNamespace(content=record["content"])
    return SimpleNamespace(
        id=record["id"],
        model=record["model"],
        service_tier=record["tier"],
        usage=SimpleNamespace(model_dump=lambda: record["usage"]),
        choices=[SimpleNamespace(message=message, finish_reason=record["finish"])],
    )


class Client:
    """Local work holds the gate. Only the network request runs in parallel.

    Configurations that send the same request for the same question share the answer,
    so removing a local step compares the same draft.
    """

    RESERVE = 0.05  # USD held for each request in transit.

    def __init__(self, log, provider, cap, earlier=None):
        self.log, self.provider, self.cap = log, provider, cap
        self.earlier = earlier  # A finished collection that may hold the same request.
        self.gate = threading.Lock()
        self.capacity = threading.Condition(self.gate)
        self.spent = sum(r["usd"] or 0 for _, r in log.all("call"))
        self.unknown = (log.count("intent") - log.count("call")) if provider else 0
        self.transit = 0

    def scope(self, key, paid=True, *, draft=None):
        def create(**request):
            nonlocal draft
            if draft is not None:
                digest, source = draft
                if fingerprint(request) != digest:
                    raise ValueError("Initial request differs from the audited draft")
                draft = None
                return self.create(key, request, paid and not source)
            return self.create(key, request, paid)

        return SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        )

    def create(self, scope, request, paid=True):
        if request["store"] is not False:
            raise ValueError("Unexpected request options")
        key = f"{scope}/{fingerprint(request)}"
        saved = self.log.get("call", key) or self.log.get("reused", key)
        if saved is None and self.earlier:
            # A rehearsal must find the same answers as the real run.
            real = request if self.provider else dict(request, model="gpt-6-luna")
            found = self.earlier.answered(scope, real)
            if found:
                saved = self.log.put("reused", key, dict(found[1], source=found[0]))
        if saved is None and not paid:
            raise ValueError(f"No earlier answer to this request: {scope}")
        if saved is None:
            saved = self.send(key, request)
        return response(saved)

    def send(self, key, request):
        if self.provider is None:
            return self.log.put("call", key, dict(simulated(request), usd=0))
        if self.log.get("intent", key):
            raise RuntimeError(
                "A previous request has no confirmed answer. Inspect it."
            )
        while self.spent + self.transit + self.RESERVE > self.cap:
            if self.transit < self.RESERVE / 2:
                raise Budget(f"US$ {self.spent:.4f} spent of {self.cap}")
            self.capacity.wait()
        if self.unknown:
            raise RuntimeError(
                "A previous request has no confirmed answer. Inspect it."
            )
        self.log.put("intent", key, time.time())
        self.transit += self.RESERVE
        start = time.monotonic()
        self.gate.release()
        try:
            r = self.provider.chat.completions.create(**request)
        finally:
            self.gate.acquire()
            self.transit -= self.RESERVE
            self.unknown += 1
            self.capacity.notify_all()
        choice = r.choices[0]
        record = dict(
            content=choice.message.content,
            finish=choice.finish_reason,
            model=r.model,
            tier=r.service_tier,
            id=r.id,
            usage=r.usage.model_dump() if r.usage else {},
            elapsed_s=time.monotonic() - start,
        )
        record["usd"] = price(record)
        self.log.put("call", key, record)
        if record["model"] != request["model"] or record["usd"] is None:
            raise ValueError("Unexpected model or price")
        self.spent += record["usd"]
        self.unknown -= 1
        return record
