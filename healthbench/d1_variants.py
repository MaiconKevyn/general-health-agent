"""One-call H.4–H.6 ablations on the frozen C.3 + D.1 path."""

import argparse
from contextlib import closing
from copy import deepcopy
import json
import os
from pathlib import Path
import time

from dotenv import dotenv_values
from openai import OpenAI
import sqlglot
from sqlglot import exp

from . import agent, combined, conditional, database, grounding, temporal
from .linking.context import ContextBuilder
from .linking.discovery import Discovery
from .prepare import ROOT

ARMS = ("h4", "h5", "h6")
OUTPUT = """
Before writing SQL, specify the expected answer as an ordered list of short
column descriptions in answer_columns. Derive the list from the user's request.
Separate attributes to return from expressions used only for filtering, ordering
or calculation. Do not add explanatory measures or identifiers unless requested
or needed to label a requested breakdown. For a single requested attribute,
return one column even when selecting by a computed metric. Preserve all requested
outputs and their order. Use explicit expressions in the outer SELECT, one per
entry. If the request cannot be answered, return an empty list and null SQL."""


def route(arm, ddl, question, dialect="SQLite"):
    if arm not in ARMS or dialect not in ("SQLite", "DuckDB"):
        raise ValueError("Unsupported arm or dialect")
    if arm == "h5":
        return conditional.route(ddl, question, None, dialect)
    return "profile" if arm == "h4" else "projection"


def projection_check(sql, columns, dialect):
    if sql is None:
        return "abstained"
    if len(sql.encode()) > grounding.MAX_SQL_BYTES:
        return "unchecked"
    try:
        trees = sqlglot.parse(sql, read=dialect.lower())
        if len(trees) != 1 or not isinstance(trees[0], exp.Query):
            return "unchecked"
        outputs = trees[0].selects
    except (sqlglot.errors.SqlglotError, RecursionError):
        return "unchecked"
    if not outputs or any(x.is_star for x in outputs):
        return "unchecked"
    return "matched" if len(outputs) == len(columns) else "mismatch"


def contract(decision):
    shape = deepcopy(agent.FORMAT)
    props = shape["json_schema"]["schema"]
    if decision == "competing":
        time_fields = temporal.response_format()["json_schema"]["schema"]["properties"]
        extra = {k: v for k, v in time_fields.items() if k.startswith("time_")}
        instructions = temporal.INSTRUCTIONS
    elif decision == "projection":
        extra = {"answer_columns": {"type": "array", "items": {"type": "string"}}}
        instructions = OUTPUT
    else:
        return shape, ""
    props["properties"] = extra | props["properties"]
    props["required"] = list(props["properties"])
    return shape, instructions


def validate(plan, decision, dialect, evidence):
    if decision == "competing":
        if plan["time_basis"] not in temporal.BASIS:
            raise ValueError("Invalid basis")
        return temporal.check(plan, dialect, evidence)
    if decision == "projection":
        return projection_check(plan["sql"], plan["answer_columns"], dialect)
    return "off"


def predict(
    client,
    model,
    ddl,
    question,
    evidence,
    *,
    arm,
    dialect="SQLite",
    reference_time=None,
):
    decision = route(arm, ddl, question, dialect)
    shape, extra = contract(decision)
    prompt = agent.messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] = (agent.SYSTEM + combined.INSTRUCTIONS + extra).replace(
        "SQLite", dialect
    )
    start = time.monotonic()
    response = client.chat.completions.create(
        model=model, messages=prompt, response_format=shape, store=False
    )
    choice = response.choices[0]
    record = dict(
        elapsed_s=round(time.monotonic() - start, 4),
        model=response.model,
        usage=response.usage.model_dump() if response.usage else {},
        tier=response.service_tier,
        response_id=response.id,
        route=decision,
    )
    try:
        plan = json.loads(choice.message.content or "")
        if (
            choice.finish_reason != "stop"
            or not isinstance(plan, dict)
            or set(plan) != set(shape["json_schema"]["schema"]["required"])
        ):
            raise ValueError("Invalid response")
        for key, value in plan.items():
            if key.endswith("_columns"):
                if not isinstance(value, list) or any(
                    not isinstance(x, str) or not x.strip() for x in value
                ):
                    raise ValueError("Invalid columns")
            elif value is not None and (
                not isinstance(value, str) or not value.strip()
            ):
                raise ValueError("Invalid field")
        check = validate(plan, decision, dialect, evidence)
    except (TypeError, ValueError):
        return dict(
            record, invalid=True, finish_reason=choice.finish_reason, check="invalid"
        )
    proposed = plan.pop("sql")
    sql = proposed if check in ("off", "matched", "none", "unchecked") else None
    return dict(record, sql=sql, proposed_sql=proposed, details=plan, check=check)


def context(db, arm):
    """Use only on databases authorized for the D.1 categorical vocabulary."""
    if arm not in ARMS:
        raise ValueError("Unknown variant")
    builder = ContextBuilder.from_database(db)
    if arm != "h4":
        return builder.build
    with closing(database.connect(db)) as conn:
        tables = [
            r[0]
            for r in conn.execute("""SELECT name FROM pragma_table_list
                  WHERE schema='main' AND type='table' AND name NOT GLOB 'sqlite_*'""")
        ]
        profile = Discovery.inspect(conn, tables, set())
    return lambda q: profile.evidence("e1", q, builder.build(q))


def ask(client, model, db, question, *, variant, reference_time=None):
    evidence = context(db, variant)(question)
    raw = predict(
        client,
        model,
        database.schema(db),
        question,
        evidence,
        arm=variant,
        reference_time=reference_time,
    )
    if raw.get("invalid"):
        raise ValueError("Invalid model output")
    result = grounding.apply(db, raw)
    sql = result["sql"]
    return dict(
        variant=variant,
        route=raw["route"],
        check=raw["check"],
        details=raw["details"],
        sql=sql,
        raw_sql=result["raw_sql"],
        grounding=result["grounding"],
        status="executed" if sql else "abstained",
        rows=database.execute(db, sql) if sql else [],
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument("--variant", required=True, choices=ARMS)
    parser.add_argument("--reference-time")
    parser.add_argument("--model", default="gpt-6-luna")
    args = parser.parse_args()
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    with OpenAI(api_key=key, timeout=120) as client:
        print(
            json.dumps(
                ask(
                    client,
                    args.model,
                    args.db,
                    args.question,
                    variant=args.variant,
                    reference_time=args.reference_time,
                ),
                ensure_ascii=False,
                default=str,
            )
        )


if __name__ == "__main__":
    main()
