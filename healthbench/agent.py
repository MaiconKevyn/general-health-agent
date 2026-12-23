"""One agent for every configuration: learn the database once, then answer."""

from functools import cached_property
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .components import (
    catalog,
    descriptions,
    output_rules,
    profile,
    prompt,
    repair,
    spelling,
    values,
)


class Knowledge:
    """What can be learned from one database without a question. Shared by configurations."""

    def __init__(self, database, client=None, model=None, dictionary=None, cache=None):
        self.database = database
        self.client, self.model = client, model
        self.dictionary = dictionary or {}
        self.cache = Path(cache) if cache else None
        self.stamp = database.stamp()
        self.version = database.fingerprint()

    @cached_property
    def linker(self):
        from .adapters import sqlite

        with sqlite.SQLite(self.database.lookup).connect() as db:
            return values.ValueLinker(values.vocabulary(db))

    @cached_property
    def profile(self):
        d = self.database
        with d.connect() as db:
            return profile.profile(db, d.names, d.public)

    @cached_property
    def induced(self):
        parts = []
        d = self.database
        for i, chunk in enumerate(descriptions.chunks(d.ddl, self.profile, d.names)):
            path = self.cache and self.cache / f"{self.version}-{self.model}-{i}.json"
            if path and path.exists():
                saved = json.loads(path.read_text())
                if saved["chunk"] != json.loads(json.dumps(chunk)):
                    raise ValueError("Changed schema or profile. Use a new cache.")
                record = saved["record"]
            else:
                record = descriptions.describe(self.client, self.model, chunk)
                if path:
                    self.cache.mkdir(parents=True, exist_ok=True, mode=0o700)
                    with NamedTemporaryFile("w", dir=self.cache, delete=False) as f:
                        json.dump(dict(chunk=chunk, record=record), f)
                    os.replace(f.name, path)
            parts.append((chunk, record))
        return descriptions.assemble(parts)

    def index(self, config, confirmed=None):
        """Remove a source before building the index, so nothing depends on it."""
        d = self.database
        external = self.dictionary if config.external else {}
        induced = self.induced if config.induced else {}
        if config.retrieval == "catalog":
            with d.connect() as db:
                facts = catalog.build(db, d.names, self.profile, external, induced)
                return catalog.Catalog(db, d.names, facts, confirmed)
        source = induced or external
        if not source.get("tables"):
            return None
        tables = source["tables"] if config.induced else d.names
        with d.connect() as db:
            return descriptions.Dictionary(db, tables, source)


class Agent:
    def __init__(self, knowledge, config, confirmed=None):
        self.k, self.config = knowledge, config
        self.db = knowledge.database
        self.index = knowledge.index(config, confirmed)

    def evidence(self, question):
        c = self.config
        result = (self.k.linker.evidence(question) if c.values else None) or {}
        found = self.index.lookup(question) if self.index else {}
        if c.retrieval == "catalog":
            result |= catalog.evidence(found) or {}
        else:
            result |= descriptions.evidence(found, c.induced) or {}
        return result or None, found

    def generate(self, question, reference_time, evidence, extra="", client=None):
        rules = output_rules.INSTRUCTIONS if self.config.output_rules else ""
        return prompt.generate(
            client or self.k.client,
            self.k.model,
            ddl=self.db.ddl,
            question=question,
            reference_time=reference_time,
            evidence=evidence,
            instructions=rules + extra,
            dialect=self.db.dialect,
        )

    def finish(self, record):
        """Apply the local steps that need no model call."""
        if self.config.spelling:
            return spelling.apply(self.db.lookup, record)
        return dict(record, raw_sql=record.get("sql"), grounding=None)

    def ask(self, question, reference_time=None, client=None):
        evidence, found = self.evidence(question)
        draft = self.finish(
            self.generate(question, reference_time, evidence, client=client)
        )
        final, calls = draft, [draft]
        signal, rows = self.observe(draft)
        first = signal
        if self.config.repair and signal in repair.TRIGGERS:
            info = repair.evidence(evidence, draft["sql"], signal)
            final = self.finish(
                self.generate(
                    question, reference_time, info, repair.INSTRUCTIONS, client
                )
            )
            calls.append(final)
            signal, rows = self.observe(final)
        if self.k.stamp != self.db.stamp():
            raise ValueError("The database changed during the session")
        if signal == "abstained":
            status = "abstained"
        else:
            status = (
                "failed"
                if signal in ("invalid", "blocked", "sql_error")
                else "executed"
            )
        return dict(
            status=status,
            sql=final.get("sql"),
            rows=rows,
            signal=signal,
            first_signal=first,
            raw_sql=final["raw_sql"],
            grounding=final["grounding"],
            provenance=found,
            calls=[{k: c[k] for k in ("model", "usage", "elapsed_s")} for c in calls],
        )

    def observe(self, record):
        if record.get("invalid"):
            return "invalid", []
        return repair.observe(self.db.execute, record["sql"])


def prepare(database, config, client, model, *, dictionary=None, cache=None):
    """Connect a database and return a function that answers questions about it."""
    knowledge = Knowledge(database, client, model, dictionary, cache)
    return Agent(knowledge, config).ask
