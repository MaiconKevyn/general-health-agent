"""One generation per arm. Only the optional clarification and plan are diagnostic."""

import json
import time
from .agent import FORMAT, messages
from .combined import INSTRUCTIONS

VARIANTS = ("f1", "f2", "f3")
DETAILS = {
    "f1": (),
    "f2": ("interpretation", "alternative", "clarification"),
    "f3": (
        "grain",
        "dimensions",
        "measures",
        "filters",
        "ranking_and_ties",
        "visible_columns",
    ),
}
PROMPTS = {
    "f1": INSTRUCTIONS,
    "f2": INSTRUCTIONS
    + """
Identify materially different interpretations of the question, using relevant
contrasts when available. Check event roles, units, populations and whether
alternative indicators disagree. Explicit user constraints take precedence.
Return a short chosen interpretation, the strongest distinct alternative and
one short clarification question in the user's language if clarification is
needed. Use null for absent fields. Do not invent business conventions. If a
defensible ordinary reading exists, give its SQL and state the assumption.
If the ambiguity prevents a defensible answer, return null SQL.""",
    "f3": """
First specify a concise analytical plan, using field names or short expressions.
Record row grain, dimensions, measures, filters, ranking and tie policy, and
visible columns in order. Use null for inapplicable fields. Distinguish entities
from events. Verify join cardinality and denominators. For a breakdown include
group identifiers and measures. For analytical comparisons, time series and
rankings, include the label and the measure or difference that gives it meaning,
unless the request limits the output. Respect explicit output requirements.
Distinguish sorted lists from top k rows and top k distinct levels. For a fixed
row count or a single winner use stable secondary keys unless ties are requested.
Check that the outer SELECT implements the plan and preserves all requested
outputs. Do not expose intermediate helpers.""",
}


def format_for(variant):
    fields = DETAILS[variant]
    if not fields:
        return FORMAT
    props = {k: {"type": ["string", "null"]} for k in (*fields, "sql")}
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "query_plan",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": props,
                "required": list(props),
                "additionalProperties": False,
            },
        },
    }


def predict(
    client,
    model,
    ddl,
    question,
    evidence,
    *,
    variant,
    dialect="SQLite",
    reference_time=None,
):
    if dialect not in ("DuckDB", "SQLite"):
        raise ValueError("Unsupported dialect")
    prompt = messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] = (prompt[0]["content"] + PROMPTS[variant]).replace(
        "SQLite", dialect
    )
    shape = format_for(variant)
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
        obj = json.loads(choice.message.content or "")
        if (
            choice.finish_reason != "stop"
            or not isinstance(obj, dict)
            or set(obj) != set(shape["json_schema"]["schema"]["required"])
            or any(
                v is not None and (not isinstance(v, str) or not v.strip())
                for v in obj.values()
            )
        ):
            raise ValueError("Invalid structure")
        return dict(record, sql=obj.pop("sql"), details=obj)
    except (ValueError, TypeError):
        return dict(record, invalid=True, finish_reason=choice.finish_reason)
