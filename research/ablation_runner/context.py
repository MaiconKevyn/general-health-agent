"""Adapters expose only authorized schema, evidence, question and clock to the arms."""

from contextlib import closing
from functools import cached_property
import os
import sqlite3


from healthbench import database
from healthbench.linking import (
    cardinality,
    induction,
    relations,
    semantics,
    semantic_catalog,
)
from healthbench.linking.context import ContextBuilder
from healthbench.linking.contrasts import contrasts
from healthbench.linking.discovery import Discovery
from healthbench.linking.documentation import Dictionary
from healthbench.linking.linker import ValueLinker
from healthbench.linking.profiler import DataProfiler
from healthbench.prepare import digest
from research import h78_catalog, sihrd9
from research.semantics import DOCUMENT
from .store import fingerprint


class Schema:
    def __init__(self, name, path, snapshot, source, transport, docs, duck_conn=None):
        self.path = path
        self.snapshot = snapshot
        self.transport = transport
        self.log = transport.log
        self.duck = duck_conn
        self.dialect = "DuckDB" if duck_conn is not None else "SQLite"
        self.scope = f"{name}/{snapshot}"
        self.public = sihrd9.LOOKUPS if duck_conn is not None else set()
        if duck_conn is not None:
            import yaml

            self.mirror = self.log.folder / "vocabulary.sqlite"

            def build():
                tmp = self.mirror.with_suffix(".tmp")
                tmp.unlink(missing_ok=True)
                ddl = sihrd9.catalog(duck_conn, tmp)
                os.replace(tmp, self.mirror)
                return dict(ddl=ddl, sha=digest(self.mirror))

            mirror = self.log.once("mirror", self.scope, snapshot, build)
            if mirror["sha"] != digest(self.mirror):
                raise ValueError("DuckDB dictionary drift")
            self.ddl = mirror["ddl"]
            doc = source / "knowledge/sihrd9.yaml"
            if digest(doc) != DOCUMENT:
                raise ValueError("Changed documentation")
            self.document = yaml.safe_load(doc.read_text())
        else:
            self.mirror = path
            self.ddl = database.schema(path)
            self.document = (
                h78_catalog.external(docs[path.stem], self.names) if docs else {}
            )
        self.identity = fingerprint([self.scope, self.ddl, self.document])

    def connect(self):
        if self.duck is not None:
            from contextlib import nullcontext

            return nullcontext(self.duck)
        return closing(database.connect(self.path))

    @cached_property
    def names(self):
        with self.connect() as db:
            return induction.columns(
                db, sihrd9.TABLES if self.duck is not None else None
            )

    @cached_property
    def vocabulary(self):
        return DataProfiler().profile(self.mirror)

    @cached_property
    def builder(self):
        return ContextBuilder(ValueLinker(self.vocabulary))

    @cached_property
    def discovery(self):
        with self.connect() as db:
            model = Discovery.inspect(db, self.names, self.public)
        # SQLite uses only the same bounded categorical domains admitted for D.1.
        if self.duck is None:
            for c in self.vocabulary.categories:
                for value in c.values:
                    model.index.add(f"{c.table}.{c.column}", value)
        return model

    @cached_property
    def profile(self):
        return self.discovery.evidence("e1", "")["profile"]

    @cached_property
    def extra(self):
        with self.connect() as db:
            return contrasts(db, self.names)

    @cached_property
    def blocks(self):
        with self.connect() as db:
            return {
                "f4": semantics.relationships(
                    db, self.names, self.public, self.discovery
                ),
                "f5": semantics.representations(db, self.names),
            }

    def dictionary(self, document, names):
        if document.get("tables"):
            with self.connect() as db:
                return Dictionary(db, names, document)

    @cached_property
    def external(self):
        return self.dictionary(self.document, self.names)

    @cached_property
    def induced(self):
        parts = []
        for i, chunk in enumerate(induction.chunks(self.ddl, self.profile, self.names)):
            client = self.transport.client(f"catalog/{self.scope}/{i}")
            parts.append(
                (chunk, induction.describe(client, self.transport.model, chunk))
            )
        return induction.assemble(parts)

    @cached_property
    def inferred(self):
        return self.dictionary(self.induced, self.induced["tables"])

    @cached_property
    def catalog(self):
        doc = self.induced
        with self.connect() as db:
            key, payload = semantic_catalog.materialize(
                self.log.folder / "catalogs",
                db,
                self.names,
                snapshot=self.snapshot,
                model=self.transport.model,
                documented=self.document,
                produce=lambda: (self.profile, doc),
                revision=fingerprint([self.identity, doc]),
            )
            return (
                key,
                payload["facts"],
                semantic_catalog.Catalog(db, self.names, payload),
            )

    @cached_property
    def graph(self):
        with self.connect() as db:
            return relations.materialize(
                self.log.folder / "graphs", db, self.names, self.catalog[0]
            )

    @cached_property
    def cardinality(self):
        def produce():
            with self.connect() as db:
                return cardinality.discover(db, self.names)

        return self.log.once("cardinality", self.scope, self.identity, produce)

    @cached_property
    def mirror_names(self):
        with closing(database.connect(self.mirror)) as db:
            return induction.columns(db)

    def probe(self, tests):
        from healthbench.linking import probes

        with self.connect() as db:
            if self.duck is None:
                db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8_000_000)
            return probes.inspect(db, self.names, tests)
