"""Baseline B.2: a declarative answer contract and SQL in one completion."""

import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from .agent import messages

INSTRUCTIONS = """
Return an answer plan followed by its SQL in the same response. Use short field names
and expressions in the plan, without explanations. For an unanswerable question
set both plan and sql to null.
Identify the entity being counted and what one output row represents. Specify the
aggregation, filters, grouping keys and any ranking requested. Distinguish entities
from events and avoid multiplying them through joins. In output_columns list only
the requested answers in order. Keys used only to group, sort or filter, auxiliary
counts, identifiers and units are not output columns unless requested. Preserve
multiple columns when requested. For yes/no questions use a SQLite boolean unless
a different representation is requested. Ensure the final SELECT matches the plan."""


class AnswerPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    intent: Literal[
        "lookup", "list", "aggregate", "existence", "comparison", "ranking", "other"
    ]
    entity: str
    row_grain: str
    aggregation: str | None
    filters: list[str]
    group_by: list[str]
    ranking: str | None
    output_columns: list[str]


class PlannedQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    plan: AnswerPlan | None
    sql: str | None

    @model_validator(mode="after")
    def check_pair(self):
        if (self.plan is None) != (self.sql is None):
            raise ValueError("Plan and SQL must be present or absent together")
        if self.plan is not None and (
            not self.sql.strip()
            or not self.plan.entity.strip()
            or not self.plan.row_grain.strip()
            or not self.plan.output_columns
            or any(not c.strip() for c in self.plan.output_columns)
        ):
            raise ValueError("Missing query or output definition")
        return self


FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "planned_query",
        "strict": True,
        "schema": PlannedQuery.model_json_schema(),
    },
}


def predict(client, model, ddl, question, reference_time=None, evidence=None):
    prompt = messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] += INSTRUCTIONS
    start = time.monotonic()
    response = client.chat.completions.create(
        model=model, messages=prompt, response_format=FORMAT, store=False
    )
    choice = response.choices[0]
    record = {
        "elapsed_s": round(time.monotonic() - start, 4),
        "model": response.model,
        "usage": response.usage.model_dump() if response.usage else {},
        "tier": response.service_tier,
        "response_id": response.id,
    }
    try:
        if choice.finish_reason != "stop":
            raise ValueError("Incomplete response")
        output = PlannedQuery.model_validate_json(choice.message.content or "")
        return dict(record, **output.model_dump())
    except ValueError:
        return dict(record, invalid=True, finish_reason=choice.finish_reason)
