"""H.1: resolve time roles in a single plan, then check column use locally."""

import json
import time

import sqlglot
from sqlglot import exp

from . import inference
from .agent import messages
from .grounding import MAX_SQL_BYTES

BASIS = ("none", "explicit", "documentation", "schema", "ambiguous")
INSTRUCTIONS = """
Resolve time roles before planning. If no time axis is needed, use none, null
event and an empty list. Otherwise name the event(s) briefly and list the
physical time column names used, unqualified, without quotes or expressions.
Select the primary time basis in this order:
1. Honor an explicit event or interval requested by the user, even if a
different reporting convention exists. A period or entity name by itself
does not specify which lifecycle event defines that period.
2. For period totals, trends, comparisons or breakdowns without an explicit
event, use the documented reporting or accounting date for that measure when
defined. Check all relevant definitions before choosing. Do not infer a
reporting convention from column order or assume the first or last event.
3. Otherwise use the event supported by the schema and ordinary meaning of
the question. If materially different choices remain equally plausible,
use ambiguous and null SQL. Do not invent a convention.
Apply the chosen axis consistently to filters, grouping and comparisons.
Keep distinct endpoints for durations, sequences and explicit event contrasts.
Do not introduce a time restriction when none is requested."""


def response_format():
    shape = inference.format_for("f3")
    schema = shape["json_schema"]["schema"]
    schema["properties"] = {
        "time_basis": {"type": "string", "enum": list(BASIS)},
        "time_event": {"type": ["string", "null"]},
        "time_columns": {"type": "array", "items": {"type": "string"}},
        **schema["properties"],
    }
    schema["required"] = list(schema["properties"])
    return shape


def check(plan, dialect, evidence):
    """Check consistency, not semantic equivalence. Never substitute a column."""
    basis, fields = plan["time_basis"], plan["time_columns"]
    if basis == "ambiguous":
        return "ambiguous"
    if plan["sql"] is None:
        return "abstained"
    if basis == "documentation" and not (evidence or {}).get("documentation", {}).get(
        "definitions"
    ):
        return "unsupported"
    if basis == "none":
        return "inconsistent" if fields or plan["time_event"] else "none"
    if not fields or not plan["time_event"]:
        return "inconsistent"
    if len(plan["sql"].encode()) > MAX_SQL_BYTES:
        return "unchecked"
    try:
        tree = sqlglot.parse_one(plan["sql"], read=dialect.lower())
        names = {col.name.casefold() for col in tree.find_all(exp.Column)}
    except (sqlglot.errors.SqlglotError, RecursionError):
        return "unchecked"
    return "matched" if all(c.casefold() in names for c in fields) else "missing"


def predict(
    client, model, ddl, question, evidence, *, dialect="SQLite", reference_time=None
):
    if dialect not in ("SQLite", "DuckDB"):
        raise ValueError("Unsupported dialect")
    prompt = messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] = (
        prompt[0]["content"] + inference.PROMPTS["f3"] + INSTRUCTIONS
    ).replace("SQLite", dialect)
    shape = response_format()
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
    )
    try:
        plan = json.loads(choice.message.content or "")
        if (
            choice.finish_reason != "stop"
            or not isinstance(plan, dict)
            or set(plan) != set(shape["json_schema"]["schema"]["required"])
            or plan["time_basis"] not in BASIS
            or not isinstance(plan["time_columns"], list)
            or any(
                not isinstance(c, str) or not c.strip() for c in plan["time_columns"]
            )
            or any(
                v is not None and (not isinstance(v, str) or not v.strip())
                for k, v in plan.items()
                if k != "time_columns"
            )
        ):
            raise ValueError("Invalid temporal plan")
    except (ValueError, TypeError):
        return dict(record, invalid=True, finish_reason=choice.finish_reason)
    status = check(plan, dialect, evidence)
    proposed = plan.pop("sql")
    sql = proposed if status in ("matched", "none", "unchecked") else None
    return dict(record, sql=sql, proposed_sql=proposed, details=plan, time_check=status)
