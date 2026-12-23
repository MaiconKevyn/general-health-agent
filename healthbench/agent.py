"""One agent for every configuration: learn the database once, then answer."""

from functools import cached_property
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .components import (
    catalog,
    compiler,
    confidence,
    descriptions,
    focus,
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
    def __init__(self, knowledge, config, confirmed=None, *, calibration=None):
        self.k, self.config = knowledge, config
        self.db = knowledge.database
        if (config.focus or config.confidence) and self.db.dialect != "SQLite":
            raise ValueError("Exploratory preset requires SQLite")
        self.calibration = calibration
        self.schema = None
        if config.focus:
            with self.db.connect() as conn:
                self.schema = focus.inspect(conn, self.db.names)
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

    def generate(
        self, question, reference_time, evidence, extra="", client=None, *, ddl=None
    ):
        rules = output_rules.INSTRUCTIONS if self.config.output_rules else ""
        return prompt.generate(
            client or self.k.client,
            self.k.model,
            ddl=ddl or self.db.ddl,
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

    def compile_draft(self, draft, question, reference_time, evidence, client, calls):
        first = last = compiler.check(self.db, draft)
        final = draft
        if first.status == "error":
            messages = prompt.messages(self.db.ddl, question, reference_time, evidence)
            rules = output_rules.INSTRUCTIONS if self.config.output_rules else ""
            messages[0]["content"] = (messages[0]["content"] + rules).replace(
                "SQLite", self.db.dialect
            )
            revised = compiler.revision_prompt(
                messages, draft["sql"], first.diagnostic, self.db.lookup
            )
            final = self.finish(
                prompt.send(client or self.k.client, self.k.model, revised)
            )
            calls.append(final)
            last = compiler.check(self.db, final)
        # G.1 exposes SQL only if it passed the final compilation check.
        if last.status != "ok":
            final = dict(final, sql=None)
        return final, dict(initial_check=first.status, final_check=last.status)

    def assess(self, draft, signal, rows, generate, calls):
        checks = []
        if signal == "ok":
            for _ in range(2):
                record = generate()
                calls.append(record)
                state, result = self.observe(record)
                checks.append(confidence.Trial(record.get("sql"), result, state))
        support = confidence.agreement(
            confidence.Trial(draft["sql"], rows, signal), checks
        )
        decision = (
            self.calibration.decide(support)
            if self.calibration and signal == "ok"
            else None
        )
        return dict(agreement=support, calibration=decision)

    def ask(self, question, reference_time=None, client=None, *, audit=False):
        if self.config.confidence and self.calibration is None and not audit:
            raise ValueError(
                "Supply independent calibration or collect audit data explicitly"
            )
        evidence, found = self.evidence(question)
        ddl = self.db.ddl
        extra = {}
        if self.config.focus:
            projected = focus.select(self.schema, question, evidence, found)
            if projected and len(projected.encode()) < len(ddl.encode()):
                ddl = projected
            extra.update(
                focused=ddl != self.db.ddl,
                schema_bytes=len(ddl.encode()),
                full_bytes=len(self.db.ddl.encode()),
            )

        def generate():
            return self.finish(
                self.generate(
                    question, reference_time, evidence, client=client, ddl=ddl
                )
            )

        draft = final = generate()
        calls = [draft]
        if self.config.compiler:
            final, extra = self.compile_draft(
                draft, question, reference_time, evidence, client, calls
            )
        signal, rows = self.observe(final)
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
        if self.config.confidence and signal in ("ok", "empty", "all_null"):
            extra = self.assess(draft, signal, rows, generate, calls)
            if not (extra["calibration"] or {}).get("accept"):
                final, signal, rows = dict(draft, sql=None), "abstained", []
        if audit:
            extra["initial_sql"] = draft.get("sql")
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
            **extra,
            calls=[{k: c[k] for k in ("model", "usage", "elapsed_s")} for c in calls],
        )

    def observe(self, record):
        if record.get("invalid"):
            return "invalid", []
        return repair.observe(self.db.execute, record["sql"])


def prepare(
    database, config, client, model, *, dictionary=None, cache=None, calibration=None
):
    """Connect a database and return a function that answers questions about it."""
    knowledge = Knowledge(database, client, model, dictionary, cache)
    return Agent(knowledge, config, calibration=calibration).ask
