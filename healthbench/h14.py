"""H.13 with question-independent observed relationships and temporal candidates."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import time

from dotenv import dotenv_values
from openai import OpenAI

from . import database, grounding, conditional, h10, h11, h12, h13
from .linking import semantic_catalog as catalog, induction, conflicts, relations
from .linking.context import ContextBuilder
from .linking.discovery import Discovery
from .prepare import ROOT, digest

ACTIVE = h13.ACTIVE | {"order"}
GUIDE = """
The local relation profile contains observations, not definitions. Interpret only
non-null bounded values. not_after means left never followed right in paired
timestamps, determines means repeated left groups mapped to one right value.
Lookup edges suggest a source to unique target in a matching domain. possible_label
is a candidate description on the lookup table. Grain describes sample repetition.
Support bands count comparable pairs, repeated groups or shared distinct keys.
A prefix may be biased. Use relations to check plausibility, never as a citation,
proof of interchangeability or a business rule. A date ordering alone cannot
establish the reporting date. Preserve the draft if the evidence is insufficient."""


def ordered_choices(context, facts, graph):
    if not conditional.temporal_question(context["question"]):
        return []
    try:
        tree = h11.query(context["draft"], context["dialect"])
        refs = conflicts.references(tree, facts)
    except h12.PARSE_ERRORS:
        return []
    options = []
    for (block, alias, current), spans in refs.items():
        for e in graph["edges"]:
            if e["kind"] != "not_after" or current not in (e["left"], e["right"]):
                continue
            other = e["right"] if current == e["left"] else e["left"]
            if (
                other not in facts
                or not conflicts.meaning(facts[other])
                or (block, alias, other) in refs
            ):
                continue
            item = dict(
                current=current,
                alternative=other,
                issue="time",
                reason="order",
                spans=[list(span) for span in sorted(set(spans))],
            )
            options.append((e["scope"] == "prefix", e["support"] != "100+", item))
    return [x[-1] for x in sorted(options, key=lambda x: x[:2])[: conflicts.LIMIT]]


def prepare_job(context, facts, graph):
    job = h13.prepare_job(context, facts)
    if job["trigger"] == "aligned":
        fields = conflicts.fields(facts)
        added = ordered_choices(context, fields, graph)
        if added:
            job.update(trigger="order", choices=added)
            for pair in added:
                for k in ("current", "alternative"):
                    name = pair[k]
                    job["entries"][name] = fields[name]
    job["relations"] = relations.relevant(graph, job["choices"])
    return job


def route(*, trigger, choices, **context):
    if trigger == "order":
        if not choices or any(c["reason"] != "order" for c in choices):
            raise ValueError("Invalid new route")
        return trigger
    return h13.route(trigger=trigger, choices=choices, **context)


def decide(review, job, trigger):
    result = h13.decide(review, job, "calendar" if trigger == "order" else trigger)
    return dict(result, route=trigger)


def predict(client, model, **job):
    trigger = route(**job)
    if trigger not in ACTIVE:
        return dict(**decide({}, job, trigger), review={})
    payload = {
        k: job[k]
        for k in (
            "question",
            "dialect",
            "reference_time",
            "evidence",
            "draft",
            "entries",
        )
    }
    payload["schema"] = job["ddl"]
    payload["alternatives"] = [
        dict(
            choice=i,
            current=c["current"],
            alternative=c["alternative"],
            occurrences=len(c["spans"]),
            positions=[p[0] for p in c["spans"]],
        )
        for i, c in enumerate(job["choices"], 1)
    ]
    profile = job["relations"]
    if not profile["edges"] and not profile["grain"]:
        original = {k: v for k, v in job.items() if k != "relations"}
        return h13.predict(client, model, **original)
    payload["relations"] = profile
    messages = [
        dict(role="system", content=h13.SYSTEM + GUIDE),
        dict(role="user", content=json.dumps(payload, ensure_ascii=False)),
    ]
    start = time.monotonic()
    res = client.chat.completions.create(
        model=model, messages=messages, response_format=h13.contract(), store=False
    )
    elapsed = round(time.monotonic() - start, 4)
    choice = res.choices[0]
    try:
        review = (
            json.loads(choice.message.content or "{}")
            if choice.finish_reason == "stop"
            else {}
        )
    except ValueError:
        review = {}
    return dict(
        **decide(review, job, trigger),
        review=review,
        elapsed_s=elapsed,
        model=res.model,
        usage=res.usage.model_dump(),
        tier=res.service_tier,
        response_id=res.id,
    )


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
        original = h10.predict(client, model, **context)
        if original.get("invalid"):
            raise ValueError("Invalid H.10 draft")
        facts = {
            k: dict(v, **index.facts.get(k, {})) for k, v in payload["facts"].items()
        }
        job = prepare_job(
            dict(context, draft=original["sql"], dialect="SQLite"), facts, graph
        )
        raw = predict(client, model, **job)
        if snapshot() != version:
            raise ValueError("Changed snapshot")
        result = grounding.apply(db, raw)
        sql = result["sql"]
        return dict(
            variant="h14",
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
