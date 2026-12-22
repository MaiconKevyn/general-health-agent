"""One private, append-only journal per experiment. Commit even partial model turns."""

from contextlib import closing, contextmanager
import fcntl
from hashlib import sha256
import json
import sqlite3
from time import monotonic
from types import SimpleNamespace
from uuid import uuid4

from healthbench.score import estimate_usd


def encode(value):
    # Preserve insertion order in prompts, particularly the response schema.
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return sha256(encode(value).encode()).hexdigest()


@contextmanager
def journal(folder, config=None):
    if config is not None:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / "writer.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        path = folder / "journal.sqlite"
        if not path.exists() and (
            config is None or set(folder.iterdir()) != {folder / "writer.lock"}
        ):
            raise ValueError("Expected new run directory or existing journal")
        with closing(sqlite3.connect(path)) as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("""CREATE TABLE IF NOT EXISTS events(
                kind TEXT, key TEXT, context TEXT, payload TEXT, digest TEXT,
                PRIMARY KEY(kind,key))""")
            log = Journal(db, folder)
            if (
                log.config is None
                and log.db.execute("SELECT 1 FROM events LIMIT 1").fetchone()
            ):
                raise ValueError("Missing run configuration")
            if log.get("complete", "generation", log.identity):
                log.check_seal("generation")
            if config is not None:
                log.once("config", "r1", {}, lambda: config)
                if {k: v for k, v in config.items() if k != "max_calls"} != {
                    k: v for k, v in log.config.items() if k != "max_calls"
                }:
                    raise ValueError("Run configuration changed. Use a new directory.")
                log.limit = config["max_calls"]
                if log.limit != log.config["max_calls"] and log.limit is None:
                    raise ValueError("Keep an explicit attempt cap")
                if not log.get("complete", "generation", log.identity):
                    log.once(
                        "cap",
                        str(log.limit),
                        log.identity,
                        lambda: dict(limit=log.limit, at_attempt=log.count("attempt")),
                    )
            yield log


class Journal:
    def __init__(self, db, folder):
        self.db, self.folder = db, folder
        self.config = self.get("config", "r1", {})
        self.identity = fingerprint(self.config)

    def get(self, kind, key, context=None):
        row = self.db.execute(
            "SELECT context,payload,digest FROM events WHERE kind=? AND key=?",
            (kind, key),
        ).fetchone()
        if row is None:
            return None
        expected, raw, digest = row
        if fingerprint([kind, key, expected, raw]) != digest:
            raise ValueError(f"Corrupt checkpoint {kind}/{key}")
        if context is not None and expected != fingerprint(context):
            raise ValueError(f"Stale checkpoint {kind}/{key}")
        return json.loads(raw)

    def put(self, kind, key, context, obj):
        data = [kind, key, fingerprint(context), encode(obj)]
        with self.db:
            self.db.execute(
                "INSERT INTO events VALUES (?,?,?,?,?)", (*data, fingerprint(data))
            )
        return obj

    def once(self, kind, key, context, fn):
        old = self.get(kind, key, context)
        if old is not None:
            return old
        obj = self.put(kind, key, context, fn())
        if kind == "config":
            self.config = obj
            self.identity = fingerprint(obj)
        return obj

    def contents(self, kinds):
        h = sha256()
        for kind, key, context, payload, digest in self.db.execute(
            "SELECT kind,key,context,payload,digest FROM events ORDER BY kind,key"
        ):
            if kind in kinds:
                if fingerprint([kind, key, context, payload]) != digest:
                    raise ValueError(f"Corrupt checkpoint {kind}/{key}")
                h.update(digest.encode())
        return h.hexdigest()

    def seal(self, name, kinds):
        expected = dict(kinds=list(kinds), digest=self.contents(kinds))
        if self.once("seal", name, self.identity, lambda: expected) != expected:
            raise ValueError("Changed journal")

    def check_seal(self, name):
        receipt = self.get("seal", name, self.identity)
        if not receipt or self.contents(receipt["kinds"]) != receipt["digest"]:
            raise ValueError("Incomplete or changed journal")

    def count(self, kind):
        return self.db.execute(
            "SELECT count(*) FROM events WHERE kind=?", (kind,)
        ).fetchone()[0]


class CallLimit(Exception):
    """Safe stop before a new provider request."""


def simulated(request):
    """Synthetic completions exercise the real decoders, independently of labels."""
    schema = request["response_format"]["json_schema"]
    props = schema["schema"]["properties"]
    values = {}
    for k, p in props.items():
        options = p.get("enum", [])
        if options:
            values[k] = next(
                (x for x in ("keep", "none", 0) if x in options), options[0]
            )
        elif p.get("type") == "array":
            values[k] = ["value"] if k == "answer_columns" else []
        elif p.get("type") == "string":
            values[k] = ""
        else:
            values[k] = None
    if schema["name"] == "glossary":
        values = dict.fromkeys(props, "sample field")
    if "sql" in props and "plan" not in props and "action" not in props:
        values["sql"] = "SELECT 1 AS value"
    return dict(
        content=encode(values),
        finish="stop",
        model="simulation",
        tier="offline",
        usage={},
        id="mock-" + uuid4().hex,
    )


def response(record):
    choice = SimpleNamespace(
        message=SimpleNamespace(content=record["content"]),
        finish_reason=record["finish"],
    )
    return SimpleNamespace(
        id=record["id"],
        choices=[choice],
        model=record["model"],
        service_tier=record["tier"],
        usage=SimpleNamespace(model_dump=lambda: record["usage"]),
    )


@contextmanager
def reuse_source(folder, config):
    if folder is None:
        yield None
        return
    path = folder / "journal.sqlite"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        original = Journal(db, folder)
        if not original.get("complete", "generation", original.identity):
            raise ValueError("Incomplete reuse source")
        for k in ("model", "protocol", "runtime", "rep", "seed", "audit"):
            if original.config[k] != config[k]:
                raise ValueError(f"Incompatible source {k}")
        common = original.config["inputs"].keys() & config["inputs"].keys()
        if not common or any(
            config["inputs"][n] != original.config["inputs"][n] for n in common
        ):
            raise ValueError("Incompatible cohorts")
        original.check_seal("generation")
        config["reuse"] = dict(
            config=original.identity, seal=original.get("seal", "generation")["digest"]
        )
        yield original


class Transport:
    def __init__(self, log, provider=None, retry=False, source=None):
        self.source = source
        self.log = log
        self.model = log.config["model"]
        self.limit = log.limit
        self.attempts = log.count("attempt")
        self.provider = provider
        self.retry = retry
        if (provider is None) != (self.model == "simulation"):
            raise ValueError("Provider mode mismatch")

    def client(self, key, duck=False):
        index = 0

        def create(**request):
            nonlocal index
            if request["store"] is not False or request["model"] != self.model:
                raise ValueError("Unexpected request options")
            if duck:
                msg = request["messages"][0]
                msg["content"] = msg["content"].replace("SQLite", "DuckDB")
            stage = f"{key}/{index}"
            index += 1
            record = self.complete(stage, request)
            if (
                not record["id"]
                or record["model"] != self.model
                or (
                    self.provider is not None
                    and record["tier"] not in ("default", "standard")
                )
            ):
                raise ValueError(
                    f"Unexpected response identity or service tier at {stage}"
                )
            return response(record)

        return SimpleNamespace(
            chat=SimpleNamespace(completions=SimpleNamespace(create=create))
        )

    def complete(self, stage, request):
        context = [self.log.identity, request]
        old = self.log.get("call", stage, context)
        if old is not None:
            return old
        if self.source is not None:
            # The same stage must have an identical serialized request. Do not
            # silently regenerate an overlapping request when its context drifts.
            previous = self.source.get("call", stage, [self.source.identity, request])
            if previous is not None:
                return self.log.put(
                    "call",
                    stage,
                    context,
                    dict(previous, reused_from=self.source.identity),
                )
        if self.limit and self.attempts >= self.limit:
            raise CallLimit
        if self.log.get("intent", stage, context):
            if not self.retry:
                raise RuntimeError(
                    f"Uncertain delivery {stage}. Inspect before --retry-uncertain."
                )
        else:
            self.log.put("intent", stage, context, True)
        self.log.put("attempt", str(self.attempts), {}, stage)
        self.attempts += 1
        start = monotonic()
        if self.provider is None:
            record = simulated(request)
        else:
            res = self.provider.chat.completions.create(**request)
            choice = res.choices[0]
            record = dict(
                content=choice.message.content,
                finish=choice.finish_reason,
                model=res.model,
                tier=res.service_tier,
                id=res.id,
                usage=res.usage.model_dump() if res.usage else {},
            )
        record.update(elapsed_s=monotonic() - start, usd=estimate_usd(record))
        self.log.put("call", stage, context, record)
        return record
