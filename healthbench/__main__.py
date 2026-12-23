"""Ask one question about a local SQLite database. This calls the provider."""

import argparse
import json
import os
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI

from .adapters.sqlite import SQLite
from .agent import prepare
from .config import PRESETS, RUNNABLE

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(prog="python -m healthbench", description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument("--config", choices=RUNNABLE, default="h10_nodoc")
    parser.add_argument("--cache", type=Path, default=ROOT / "runs/catalogs")
    parser.add_argument("--dictionary", type=Path, help="Authorized JSON definitions")
    parser.add_argument("--reference-time")
    parser.add_argument("--model", default="gpt-6-luna")
    args = parser.parse_args()
    config = PRESETS[args.config]
    if bool(args.dictionary) != config.external:
        parser.error("Use --dictionary only with a configuration that reads one")
    key = os.getenv("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    if not key:
        parser.error("Set OPENAI_API_KEY")
    with OpenAI(api_key=key, timeout=120, max_retries=2) as client:
        ask = prepare(
            SQLite(args.db),
            config,
            client,
            args.model,
            dictionary=json.loads(args.dictionary.read_text())
            if args.dictionary
            else None,
            cache=args.cache,
        )
        result = ask(args.question, args.reference_time)
    print(json.dumps(result, ensure_ascii=False, default=str, indent=2))


if __name__ == "__main__":
    main()
