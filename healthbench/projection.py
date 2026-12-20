"""C.1 asks the same generator to map the question to its visible outputs."""

import json
import time

from .agent import FORMAT, messages
from .output import INSTRUCTIONS as BASE

# One additional instruction block. No schema names, label access or row rewriting.
PROJECTION = """
Determine the final projection from this question before writing SQL.
Map each requested answer to an expression in the outer SELECT, in request order.
Separate what to return from how to compute it:
- For a list of entities identified by a criterion, return the requested entity
  attributes alone. A frequency, score or position used to choose them stays
  internal unless the question also asks for it.
- For a sequence of measurements over intervals, return the requested measure
  alone when time only defines the intervals. Return time too if requested.
- For a labeled breakdown or a request to identify each group with its measures,
  include the group labels and all requested measures. Keep multiple attributes
  and side-by-side comparisons when requested.
Check that every visible expression answers a part of the question and every
requested part is present. Keep helper expressions inside the query."""


def predict(client, model, ddl, question, reference_time=None, evidence=None):
    prompt = messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] += BASE + PROJECTION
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
