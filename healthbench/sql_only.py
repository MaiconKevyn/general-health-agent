"""SQL-only transport for new instructions. Mirrors the frozen B.1 contract."""

import json
import time

from .agent import FORMAT, messages


def generate_sql(
    client, model, ddl, question, reference_time=None, evidence=None, *, instructions
):
    prompt = messages(ddl, question, reference_time, evidence)
    prompt[0]["content"] += instructions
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
