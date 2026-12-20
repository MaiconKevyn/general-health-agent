"""Try the same baseline on a local SQLite database without gold labels."""

import argparse
import json
import os
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from .agent import predict
from .database import execute, schema
from .prepare import ROOT


def ask(client, model, db, question, reference_time=None, variant="a"):
    hint = None
    if variant in ("b", "b1", "b2", "c1", "c2", "c3"):
        from .linking.context import ContextBuilder

        hint = ContextBuilder.from_database(db).build(question)
    elif variant != "a":
        raise ValueError("Unknown baseline")
    generator = predict
    if variant == "b1":
        from .output import predict as generator
    elif variant == "c1":
        from .projection import predict as generator
    elif variant == "c2":
        from .ranking import predict as generator
    elif variant == "c3":
        from .combined import predict as generator
    elif variant == "b2":
        from .planning import predict as generator
    pred = generator(client, model, schema(db), question, reference_time, hint)
    plan = {"plan": pred["plan"]} if variant == "b2" and "plan" in pred else {}
    if pred.get("invalid"):
        raise ValueError("Invalid model output")
    if pred["sql"] is None:
        return {**plan, "sql": None, "status": "abstained"}
    return {
        **plan,
        "sql": pred["sql"],
        "rows": execute(db, pred["sql"]),
        "status": "executed",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument("--reference-time")
    parser.add_argument("--model")
    parser.add_argument(
        "--variant",
        choices=["a", "b", "b1", "b2", "c1", "c2", "c3"],
        default="a",
        help="B, B.1, B.2, C.1, C.2 and C.3 send matching categorical values. Use only with public data.",
    )
    args = parser.parse_args()
    env = {**dotenv_values(ROOT / ".env"), **os.environ}
    if not env.get("OPENAI_API_KEY"):
        parser.error("Set OPENAI_API_KEY")
    with OpenAI(api_key=env["OPENAI_API_KEY"], timeout=100) as client:
        result = ask(
            client,
            args.model or env.get("SQL_MODEL") or "gpt-6-luna",
            args.db,
            args.question,
            args.reference_time,
            args.variant,
        )
    print(json.dumps(result, ensure_ascii=False, default=str, indent=2))
