"""R1. No network unless generate --model gpt-6-luna --max-calls N is explicit."""

import argparse
from contextlib import closing, nullcontext
import json
import os
from pathlib import Path
import sqlite3

from research import ablation_plan as plan, sihrd9
from research.variability_generate import private
from . import evaluate, protocol
from .store import journal, Transport, CallLimit, reuse_source


def positive(raw):
    n = int(raw)
    if n < 1:
        raise argparse.ArgumentTypeError("Expected a positive integer")
    return n


def arguments(argv, design=protocol.R1):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("plan", "check", "generate", "score", "report", "status")
    )
    parser.add_argument(
        "--model", choices=("simulation", sihrd9.MODEL), default="simulation"
    )
    parser.add_argument(
        "--datasets",
        nargs="+",
        choices=protocol.DATASETS,
        default=list(protocol.DATASETS),
    )
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument("--variants", nargs="+", choices=design.arms)
    if design.groups:
        variants.add_argument(
            "--group",
            choices=design.groups,
            help="Core contrasts or a research question with its comparators",
        )
    parser.add_argument(
        "--scope",
        choices=("smoke", "per-db", "development", "other", "full"),
        default="smoke",
    )
    parser.add_argument("--rep", type=positive, default=1)
    parser.add_argument(
        "--max-calls",
        type=positive,
        help="Cumulative cap including catalog and uncertain attempts",
    )
    parser.add_argument("--retry-uncertain", action="store_true")
    parser.add_argument("--reuse-from", type=Path)
    for name in ("inventory", "db", "source", "out"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args(argv)
    if args.variants is None:
        group = getattr(args, "group", None)
        if group and args.action not in ("plan", "check", "generate"):
            parser.error("The recorded selection applies to this action")
        args.variants = [
            a for a in design.arms if not group or a in design.groups[group]
        ]
    for items in (args.datasets, args.variants):
        if len(set(items)) != len(items):
            parser.error("Repeated selection")
    if args.reuse_from:
        if args.action != "generate":
            parser.error("--reuse-from applies only to generation")
        args.reuse_from = private(args.reuse_from)
    if args.action not in ("check", "plan"):
        if not args.out:
            parser.error("Missing --out")
        args.out = private(args.out)
    if args.action in ("check", "generate", "score") and not args.inventory:
        parser.error("Missing --inventory")
    if args.action == "generate" and args.model != "simulation" and not args.max_calls:
        parser.error("Real generation requires --max-calls")
    return args


def provider(model):
    if model == "simulation":
        return nullcontext()
    from dotenv import dotenv_values
    from openai import OpenAI

    key = os.getenv("OPENAI_API_KEY") or dotenv_values(plan.ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    if not key:
        raise ValueError("Missing API credentials")
    return OpenAI(api_key=key, timeout=120, max_retries=0)


def status(folder):
    path = folder / "journal.sqlite"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        config = json.loads(
            db.execute("SELECT payload FROM events WHERE kind='config'").fetchone()[0]
        )
        counts = dict(db.execute("SELECT kind,count(*) FROM events GROUP BY kind"))
        print(
            json.dumps(
                dict(
                    model=config["model"],
                    expected=config["expected"],
                    saved=counts,
                    uncertain=db.execute(
                        "SELECT count(*) FROM events i WHERE kind='intent' AND NOT EXISTS (SELECT 1 FROM events c WHERE c.kind='call' AND c.key=i.key)"
                    ).fetchone()[0],
                )
            )
        )


def main(argv=None, design=protocol.R1):
    args = arguments(argv, design)
    if args.action == "plan":
        rows = design.verify()
        sizes = plan.read(plan.SPEC / "matrix.csv")
        config = dict(
            positions={
                r["dataset"]: range(int(r["n"]))
                for r in sizes
                if r["dataset"] in args.datasets
            },
            arms=protocol.selection(args.variants, design),
        )
        print("Arms", *config["arms"])
        print("Full population", protocol.describe(rows, config, design))
        return
    if args.action == "status":
        return status(args.out)
    if args.action in ("score", "report"):
        with journal(args.out) as log:
            cfg = log.config
            if (
                cfg["protocol"] != design.name
                or cfg["runtime"]["runner"] != design.runtime()["runner"]
            ):
                raise ValueError("Changed runner")
            if args.action == "score":
                args.datasets = list(cfg["positions"])
                args.variants = cfg["requested"]
                for name in ("model", "scope", "max_calls", "rep"):
                    setattr(args, name, cfg[name])
                if protocol.preflight(args, design)[0] != {
                    k: v for k, v in cfg.items() if k != "reuse"
                }:
                    raise ValueError("Changed scoring environment")
                evaluate.score(log, args, design)
            evaluate.report(log, design)
        return
    config, inputs, hashes = protocol.preflight(args, design)
    print(args.action, args.model, config["expected"], flush=True)
    if args.action == "check":
        return
    with (
        reuse_source(args.reuse_from, config) as source,
        journal(args.out, config) as log,
        provider(args.model) as client,
    ):
        transport = Transport(log, client, args.retry_uncertain, source)
        try:
            protocol.generate(log, transport, inputs, hashes, args, design)
        except CallLimit:
            raise SystemExit(
                "Cumulative call limit reached. Run is incomplete."
            ) from None
    status(args.out)


if __name__ == "__main__":
    os.umask(0o077)
    main()
