"""Ask F.4–F.6 or H.1–H.3 about an authorized SQLite database. Only named public catalogs supply literals."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from . import conditional, grounding, temporal
from .inference import predict
from .linking import coverage
from .linking.semantics import VARIANTS, evidence, relationships, representations
from .linking.documentation import Dictionary
from .database import connect, execute, schema
from .linking.catalog import DatabaseCatalog
from .linking.context import ContextBuilder
from .linking.discovery import Discovery
from .linking.linker import ValueLinker
from .linking.profiler import DataProfiler
from .prepare import ROOT


def ask(
    client,
    model,
    db,
    question,
    *,
    variant,
    public=(),
    reference_time=None,
    dictionary=None,
):
    if variant not in (*VARIANTS, "h1", "h2", "h3"):
        raise ValueError("Unknown inference variant")
    public = set(public)
    with closing(connect(db)) as conn:
        tables = [
            r[0]
            for r in conn.execute("""SELECT name FROM pragma_table_list
            WHERE schema='main' AND type='table' AND name NOT GLOB 'sqlite_*'""")
        ]
        profile = Discovery.inspect(conn, tables, public)
        blocks = {}
        docs = None
        if variant == "f4":
            blocks[variant] = relationships(conn, tables, public, profile)
        elif variant == "f5":
            blocks[variant] = representations(conn, tables)
        elif dictionary is not None:
            docs = Dictionary(conn, tables, dictionary)
    base = None
    if public:
        categories = DataProfiler().profile(db).categories
        approved = DatabaseCatalog(
            categories=[x for x in categories if x.table in public]
        )
        base = ContextBuilder(ValueLinker(approved)).build(question)
    context = profile.evidence("e1", question, base)
    if variant in VARIANTS or docs is not None:
        context = evidence(
            variant if variant in VARIANTS else "f6", question, context, blocks, docs
        )
    planner = {
        "h1": temporal.predict,
        "h2": conditional.predict,
        "h3": conditional.predict,
    }.get(variant, predict)
    ddl = schema(db)
    pred = planner(
        client,
        model,
        ddl,
        question,
        context,
        **({"variant": "f3"} if variant in VARIANTS else {}),
        reference_time=reference_time,
    )
    metadata = {}
    if variant == "h3" and not pred.get("invalid"):
        original = grounding.apply(db, pred)
        report = coverage.inspect(
            original.get("sql"),
            ddl,
            lambda sql, timeout: execute(db, sql, timeout),
            public=public,
        )
        job = dict(
            ddl=ddl, question=question, evidence=context, reference_time=reference_time
        )
        candidate = coverage.revise(client, model, job, pred, report)
        metadata = dict(coverage=report, reviewed=candidate is not pred)
        if not candidate.get("invalid"):
            pred = candidate
    if pred.get("invalid"):
        raise ValueError("Invalid model output")
    result = grounding.apply(db, pred)
    sql = result["sql"]
    return dict(
        variant=variant,
        **metadata,
        sql=sql,
        details=result["details"],
        raw_sql=result["raw_sql"],
        grounding=result["grounding"],
        status="executed" if sql else "abstained",
        rows=execute(db, sql) if sql else [],
        **{k: pred[k] for k in ("time_check", "route") if k in pred},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument(
        "--variant", choices=(*VARIANTS, "h1", "h2", "h3"), required=True
    )
    parser.add_argument("--public-table", action="append", default=[])
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--reference-time")
    parser.add_argument(
        "--dictionary",
        type=Path,
        help="Authorized JSON or YAML data dictionary, required for F.6",
    )
    args = parser.parse_args()
    dictionary = None
    if args.variant == "f6" or (args.variant in ("h1", "h2", "h3") and args.dictionary):
        if not args.dictionary:
            parser.error("--dictionary is required for F.6")
        text = args.dictionary.read_text()
        if args.dictionary.suffix.lower() == ".json":
            dictionary = json.loads(text)
        else:
            import yaml

            dictionary = yaml.safe_load(text)
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    if not key:
        parser.error("Set OPENAI_API_KEY")
    with OpenAI(api_key=key, timeout=100) as client:
        print(
            json.dumps(
                ask(
                    client,
                    args.model,
                    args.db,
                    args.question,
                    variant=args.variant,
                    public=args.public_table,
                    dictionary=dictionary,
                    reference_time=args.reference_time,
                ),
                default=str,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
