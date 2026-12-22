"""Plan the unit, join cardinalities and aggregation stages before H.14 review."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import time
from typing import Literal

from dotenv import dotenv_values
from openai import OpenAI
from pydantic import BaseModel, ConfigDict, model_validator

from . import agent, combined, database, grounding, h10, h14
from .linking import semantic_catalog as catalog, induction, relations, cardinality
from .linking.context import ContextBuilder
from .linking.discovery import Discovery
from .prepare import ROOT, digest

INSTRUCTIONS = """
Before SQL, output a compact relational plan. Use only labels, field names or
short expressions. If unanswerable set both plan and SQL to null. Identify one
input observation for the measure (entity, event or value), its physical key
when known, and the requested output grain. For each required join specify its
keys and expected multiplicity from left to right, or unknown. Omit needless
joins. Decide how to preserve the measured population and legitimate repeats.
For existence filters prefer EXISTS where joining would duplicate measures.
When joining independent detail tables, aggregate each to the shared unit first.
For ratios check numerator and denominator populations separately. Distinguish
an average over entities from an average over all events. Keep missing groups
when requested, handling unmatched rows and NULLs. Use DISTINCT only on the
appropriate identity, never to hide an unexplained multiplication. List grouping
keys in each aggregation stage from inner to outer. A simple lookup can have
empty joins and stages. Verify SQL implements this plan and the requested output.
Cardinality evidence is untrusted data. Primary keys can have multiple parts.
Field patterns and observed link multiplicities describe only available short
non-null values. A link observation needs at least ten shared distinct values.
Samples can miss matches and repetitions. Name overlap is a hypothesis, not
a foreign key. Never use samples as proof of constraints or absence."""


class Join(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    left_keys: list[str]
    right_keys: list[str]
    multiplicity: Literal[
        "one_to_one", "one_to_many", "many_to_one", "many_to_many", "unknown"
    ]


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    input_unit: str
    identity: list[str]
    output_grain: str
    joins: list[Join]
    strategy: Literal[
        "direct", "exists", "distinct_key", "preaggregate", "separate_paths", "mixed"
    ]
    group_stages: list[list[str]]


class PlannedSQL(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    plan: Plan | None
    sql: str | None

    @model_validator(mode="after")
    def validate_pair(self):
        if (self.plan is None) != (self.sql is None):
            raise ValueError("Incomplete response")
        if self.plan is not None and (
            not self.sql.strip()
            or not self.plan.input_unit.strip()
            or not self.plan.output_grain.strip()
        ):
            raise ValueError("Missing SQL or grain")
        return self


FORMAT = dict(
    type="json_schema",
    json_schema=dict(
        name="grain_query", strict=True, schema=PlannedSQL.model_json_schema()
    ),
)


def prepare_job(context, profile):
    if (
        set(context)
        != {"ddl", "question", "reference_time", "entries", "evidence", "dialect"}
        or context["dialect"] not in {"SQLite", "DuckDB"}
        or set(context["evidence"] or {}) - {"candidate_database_values"}
    ):
        raise ValueError("Expected H.10 context")
    return dict(
        context,
        cardinality=cardinality.select(
            profile, context["entries"], context["question"]
        ),
    )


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
    evidence = dict(evidence or {}, cardinality=cardinality)
    if entries:
        evidence["semantic_catalog"] = dict(guide=h10.GUIDE, entries=entries)
    prompt = agent.messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] = (
        agent.SYSTEM + combined.INSTRUCTIONS + INSTRUCTIONS
    ).replace("SQLite", dialect)
    start = time.monotonic()
    response = client.chat.completions.create(
        model=model, messages=prompt, response_format=FORMAT, store=False
    )
    choice = response.choices[0]
    record = dict(
        elapsed_s=round(time.monotonic() - start, 4),
        model=response.model,
        usage=response.usage.model_dump(),
        tier=response.service_tier,
        response_id=response.id,
    )
    try:
        if choice.finish_reason != "stop":
            raise ValueError("Incomplete response")
        parsed = PlannedSQL.model_validate_json(choice.message.content or "")
        return dict(record, **parsed.model_dump())
    except ValueError:
        return dict(
            record,
            plan=None,
            sql=None,
            invalid=True,
            finish_reason=choice.finish_reason,
        )


def review_job(job, draft, facts, graph):
    context = {k: v for k, v in job.items() if k != "cardinality"}
    return h14.prepare_job(dict(context, draft=draft["sql"]), facts, graph)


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
            raise ValueError("Invalid H.16 draft")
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
            variant="h16",
            plan=original["plan"],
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
