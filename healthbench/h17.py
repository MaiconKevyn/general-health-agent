"""Generate SQL directly with H.16 cardinality evidence and H.14 field review."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from . import database, grounding, h10, h14, h16, inference
from .linking import semantic_catalog as catalog, induction, relations, cardinality
from .linking.context import ContextBuilder
from .linking.discovery import Discovery
from .prepare import ROOT, digest

prepare_job = h16.prepare_job
review_job = h16.review_job


def predict(
    client,
    model,
    *,
    ddl,
    question,
    reference_time,
    entries,
    evidence,
    dialect,
    cardinality,
):
    """F.1 uses the frozen C.3 SQL-only transport with dialect adaptation."""
    if set(evidence or {}) - {"candidate_database_values"}:
        raise ValueError("Expected D.1 context")
    evidence = dict(evidence or {}, cardinality=cardinality)
    if entries:
        evidence["semantic_catalog"] = dict(guide=h10.GUIDE, entries=entries)
    record = inference.predict(
        client,
        model,
        ddl,
        question,
        evidence,
        variant="f1",
        dialect=dialect,
        reference_time=reference_time,
    )
    record.pop("details", None)
    record.setdefault("sql", None)
    return record


def prepare(client, model, db, cache, external=None, confirmed=None):
    """Prepare a private catalog and return an ask function for this snapshot."""

    def snapshot():
        if Path(str(db) + "-wal").exists():
            raise ValueError("Use a static SQLite snapshot")
        return digest(db)

    version = snapshot()
    ddl = database.schema(db)
    builder = ContextBuilder.from_database(db)
    with closing(database.connect(db)) as conn:
        names = induction.columns(conn)

        def produce():
            profile = Discovery.inspect(conn, list(names)).evidence("e1", "")["profile"]
            doc = induction.assemble(
                (part, induction.describe(client, model, part))
                for part in induction.chunks(ddl, profile, names)
            )
            if snapshot() != version:
                raise ValueError("Changed snapshot")
            return profile, doc

        key, payload = catalog.materialize(
            cache,
            conn,
            names,
            snapshot=version,
            model=model,
            documented=external or {},
            produce=produce,
            revision="h8-v1",
        )
        index = catalog.Catalog(conn, names, payload, confirmed)
        graph = relations.materialize(cache / "relations", conn, names, key)

        profile = cardinality.discover(conn, names)

    def ask(question, reference_time=None):
        if snapshot() != version:
            raise ValueError("Changed snapshot")
        entries = index.lookup(question)
        context = dict(
            ddl=ddl,
            question=question,
            reference_time=reference_time,
            evidence=builder.build(question),
            entries=entries,
        )
        initial = prepare_job(dict(context, dialect="SQLite"), profile)
        original = predict(client, model, **initial)
        if original.get("invalid"):
            raise ValueError("Invalid H.17 draft")
        facts = {
            k: dict(v, **index.facts.get(k, {})) for k, v in payload["facts"].items()
        }
        job = review_job(initial, original, facts, graph)
        raw = h14.predict(client, model, **job)
        if snapshot() != version:
            raise ValueError("Changed snapshot")
        result = grounding.apply(db, raw)
        sql = result["sql"]
        return dict(
            variant="h17",
            cardinality=initial["cardinality"],
            relations=job["relations"],
            choices=job["choices"],
            route=raw["route"],
            draft=original["sql"],
            decision=raw["decision"],
            review=raw["review"],
            catalog=key,
            provenance=job["entries"],
            sql=sql,
            raw_sql=result["raw_sql"],
            grounding=result["grounding"],
            status="executed" if sql else "abstained",
            rows=database.execute(db, sql) if sql else [],
        )

    return ask


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--dictionary", type=Path)
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--reference-time")
    args = parser.parse_args()
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    with OpenAI(api_key=key, timeout=120) as client:
        ask = prepare(
            client,
            args.model,
            args.db,
            args.cache,
            json.loads(args.dictionary.read_text()) if args.dictionary else None,
        )
        print(
            json.dumps(
                ask(args.question, args.reference_time), ensure_ascii=False, default=str
            )
        )
