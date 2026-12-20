"""B.1 keeps B.2's answer instructions and B's SQL-only response format."""

import json
import time

from .agent import FORMAT, messages

# Keep this literal auditable independently of future changes to planning.py.
# test_b1_matches_b2_instructions checks the exact differences.
INSTRUCTIONS = """
Identify the entity being counted and what one output row represents. Specify the
aggregation, filters, grouping keys and any ranking requested. Distinguish entities
from events and avoid multiplying them through joins. In the final SELECT list only
the requested answers in order. Keys used only to group, sort or filter, auxiliary
counts, identifiers and units are not output columns unless requested. Preserve
multiple columns when requested. For yes/no questions use a SQLite boolean unless
a different representation is requested."""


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
        result = json.loads(choice.message.content or "")
        if (
            choice.finish_reason != "stop"
            or not isinstance(result, dict)
            or result.keys() != {"sql"}
        ):
            raise ValueError
        sql = result["sql"]
        if sql is not None and (not isinstance(sql, str) or not sql.strip()):
            raise ValueError
        return dict(record, sql=sql)
    except (ValueError, TypeError):
        return dict(record, invalid=True, finish_reason=choice.finish_reason)
