"""Ask F.1–F.3 about an authorized SQLite database. Only named public catalogs supply literals."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from . import grounding
from .inference import predict, VARIANTS
from .linking.contrasts import contrasts
from .database import connect, execute, schema
from .linking.catalog import DatabaseCatalog
from .linking.context import ContextBuilder
from .linking.discovery import Discovery
from .linking.linker import ValueLinker
from .linking.profiler import DataProfiler
from .prepare import ROOT


def ask(client, model, db, question, *, variant, public=(), reference_time=None):
    if variant not in VARIANTS:
        raise ValueError("Unknown inference variant")
    public = set(public)
    with closing(connect(db)) as conn:
        tables = [
            r[0]
            for r in conn.execute("""SELECT name FROM pragma_table_list
            WHERE schema='main' AND type='table' AND name NOT GLOB 'sqlite_*'""")
        ]
        profile = Discovery.inspect(conn, tables, public)
        extra = contrasts(conn, tables)[variant] if variant != "f3" else {}
    base = None
    if public:
        categories = DataProfiler().profile(db).categories
        approved = DatabaseCatalog(
            categories=[x for x in categories if x.table in public]
        )
        base = ContextBuilder(ValueLinker(approved)).build(question)
    evidence = profile.evidence("e1", question, base) | extra
    pred = predict(
        client,
        model,
        schema(db),
        question,
        evidence,
        variant=variant,
        reference_time=reference_time,
    )
    if pred.get("invalid"):
        raise ValueError("Invalid model output")
    result = grounding.apply(db, pred)
    sql = result["sql"]
    return dict(
        variant=variant,
        sql=sql,
        details=result["details"],
        raw_sql=result["raw_sql"],
        grounding=result["grounding"],
        status="executed" if sql else "abstained",
        rows=execute(db, sql) if sql else [],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument("--variant", choices=VARIANTS, required=True)
    parser.add_argument("--public-table", action="append", default=[])
    parser.add_argument("--model", default="gpt-6-luna")
    parser.add_argument("--reference-time")
    args = parser.parse_args()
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
                    reference_time=args.reference_time,
                ),
                default=str,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
