"""Run configurations on the same questions. Real generation needs an explicit budget.

plan      count questions, without opening a database
generate  answer the questions. Offline unless --model names a provider model
score     compare with the references, only after every answer is saved
publish   write outcomes without questions, SQL or values to results/
"""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from dataclasses import asdict
from datetime import date
import os
from pathlib import Path
import random
import sqlite3
import threading

from evaluation import datasets
from healthbench.config import PRESETS, RUNNABLE
from . import report
from .families import family_for
from .journal import Client, journal
from .replay import Journal as Earlier
from .selection import ARMS, Selection

MODEL = "gpt-6-luna"
SEED = 20261222


def settings(preset):
    # Keep the original journal encoding for presets already being collected.
    values = asdict(preset)
    for field in ("compiler", "focus", "confidence"):
        if not values[field]:
            del values[field]
    return values


def config(args, earlier=None):
    reuse = dict(reuse=earlier.identity) if earlier else {}
    if isinstance(earlier, Selection):
        reuse.update(repair_source=earlier.supplement)
    return reuse | dict(
        model=args.model,
        scope=args.scope,
        datasets=args.datasets,
        # Slow queries may finish in one version and time out in another.
        sqlite=sqlite3.sqlite_version,
        configs={name: settings(PRESETS[name]) for name in args.configs},
    )


def reusable(args):
    if getattr(args, "reuse_repair", None):
        if (
            not args.reuse
            or tuple(args.configs) != ARMS
            or args.scope != "full"
            or args.model != MODEL
        ):
            raise ValueError("Selection requires full Luna, P9.1 and " + " ".join(ARMS))
        return Selection(args.reuse, args.reuse_repair)
    return Earlier(args.reuse) if getattr(args, "reuse", None) else None


def population(name, args):
    items = datasets.load(name, args.source, args.db)
    chosen = (
        datasets.sample(name, items) if args.scope == "sample" else range(len(items))
    )
    return [(i, items[i]) for i in chosen]


def adapter(name, path, folder):
    if name == "sihrd9":
        from evaluation import sihrd9

        return sihrd9.database(path, folder / "sihrd9")
    from healthbench.adapters.sqlite import SQLite

    return SQLite(path)


def provider(model):
    if model == "simulation":
        return nullcontext()
    from dotenv import dotenv_values
    from openai import OpenAI

    key = os.getenv("OPENAI_API_KEY") or dotenv_values(datasets.ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    if not key:
        raise SystemExit("Set OPENAI_API_KEY")
    return OpenAI(api_key=key, timeout=120, max_retries=0)


class Executor:
    """Run each query once per question, and SQLite queries outside the gate.

    Each worker answers one question at a time, so its memory holds that question.
    """

    def __init__(self, gate):
        self.gate, self.local = gate, threading.local()

    def reset(self):
        self.local.known = {}

    def wrap(self, db):
        execute = db.execute

        def run(sql):
            try:
                return execute(sql), None
            except Exception as exc:
                return None, exc

        def once(sql):
            known = self.local.known
            if sql not in known:
                # DuckDB shares one connection, so it keeps the gate.
                if db.dialect == "SQLite":
                    self.gate.release()
                    try:
                        known[sql] = run(sql)
                    finally:
                        self.gate.acquire()
                else:
                    known[sql] = run(sql)
            rows, exc = known[sql]
            if exc:
                raise exc
            return rows

        db.execute = once
        return db


def generate(args):
    from healthbench.agent import Agent, Knowledge

    audit = getattr(args, "action", None) == "audit"
    with (
        journal(args.out) as log,
        nullcontext() if audit else provider(args.model) as remote,
    ):
        earlier = reusable(args)
        selection = isinstance(earlier, Selection)
        if audit and not selection:
            raise ValueError("Audit requires --reuse-repair")
        log.freeze("config", "run", config(args, earlier))
        client = Client(log, remote, args.max_usd, earlier)
        learned = {}
        executor = Executor(client.gate)

        def agent(name, case, preset):
            key = name, str(case.db)
            if key not in learned:
                db = executor.wrap(adapter(name, case.db, args.out))
                document = datasets.dictionaries(name, args.source)(db)
                scope = client.scope(f"catalog/{name}/{db.path.stem}", paid=not earlier)
                learned[key] = Knowledge(db, scope, args.model, document), {}
            knowledge, agents = learned[key]
            if preset not in agents:
                agents[preset] = Agent(knowledge, PRESETS[preset])
            return agents[preset]

        def answer(name, i, case):
            executor.reset()
            with client.gate:
                for preset in args.configs:
                    key = f"{name}/{i}/{preset}"
                    if log.get("prediction", key):
                        continue
                    if selection and preset == "d1":
                        log.put("prediction", key, earlier.baseline(f"{name}/{i}"))
                        continue
                    result = agent(name, case, preset).ask(
                        case.question,
                        case.reference_time,
                        # The candidate itself was already paid for.
                        client=client.scope(
                            f"{name}/{i}",
                            paid=not (earlier and preset == "h10_nodoc"),
                            draft=earlier.drafts[f"{name}/{i}"] if selection else None,
                        ),
                    )
                    kept = ("status", "sql", "raw_sql", "signal", "first_signal")
                    log.put(
                        "prediction",
                        key,
                        {k: result[k] for k in kept} | dict(calls=len(result["calls"])),
                    )

        jobs = [(n, i, c) for n in args.datasets for i, c in population(n, args)]
        random.Random(SEED).shuffle(jobs)
        with client.gate:
            # Learn each database once, before any worker can ask for the same catalog.
            for name, case in {str(c.db): (n, c) for n, _, c in jobs}.values():
                for preset in args.configs:
                    agent(name, case, preset)
            if selection:
                plan = earlier.audit(jobs, agent)
                print("Drafts:", plan["counts"], flush=True)
                if audit:
                    log.freeze("audit", "selection", plan)
                    return
                if log.get("audit", "selection") != plan:
                    raise ValueError("Run audit first and verify identical sources")
        with ThreadPoolExecutor(args.workers) as pool:
            futures = [pool.submit(answer, *job) for job in jobs]
            try:
                for f in as_completed(futures):
                    f.result()
            except BaseException:
                pool.shutdown(cancel_futures=True)
                raise
        print(log.count("prediction"), "answers", log.count("call"), "calls")
        print(log.count("reused"), "answers reused from the earlier collection")
        print(f"US$ {client.spent:.4f}")


def score(args):
    from evaluation.scorers import Scorer

    with journal(args.out) as log:
        earlier = reusable(args)
        settings = log.freeze("config", "run", config(args, earlier))
        for name in args.datasets:
            items = population(name, args)
            keys = [f"{name}/{i}/{p}" for i, _ in items for p in settings["configs"]]
            if any(log.get("prediction", k) is None for k in keys):
                raise SystemExit(f"Incomplete answers in {name}")
        for name in args.datasets:
            duck = name == "sihrd9"
            db = adapter(name, args.db, args.out) if duck else None
            scorer = Scorer(db, args.source if duck else None)
            for i, case in population(name, args):
                known = earlier.scored(f"{name}/{i}") if earlier else {}
                if earlier and not known:
                    raise SystemExit(f"The earlier collection has no score: {name}/{i}")
                for preset in settings["configs"]:
                    key = f"{name}/{i}/{preset}"
                    p, s = log.get("prediction", key), log.get("score", key)
                    query = p["sql"], p["signal"] == "invalid"
                    if s is None:
                        s = known.get(query) or scorer(case, *query)
                        log.put("score", key, s)
                    known.setdefault(query, s)
            print(name, "scored", flush=True)


def publish(args):
    path = report.RESULTS / "outcomes" / f"{args.name}.csv"
    if path.exists():
        raise SystemExit(f"{path} already exists")
    with journal(args.out) as log:
        settings = log.freeze("config", "run", config(args, reusable(args)))
        if settings["model"] == "simulation":
            raise SystemExit("Never publish a simulation")
        scores = dict(log.all("score"))
        expected = {
            f"{name}/{i}/{preset}"
            for name in args.datasets
            for i, _ in population(name, args)
            for preset in settings["configs"]
        }
        if (
            not expected
            or scores.keys() != expected
            or {k for k, _ in log.all("prediction")} != expected
        ):
            raise SystemExit("Score the complete run first")
        rows = []
        # A query near the time limit may pass once and fail once. Identical queries
        # keep the first score, so a pair never differs without a different query.
        order = {preset: n for n, preset in enumerate(settings["configs"])}
        known = {}
        for key in sorted(scores, key=lambda k: order[k.split("/")[2]]):
            name, i, preset = key.split("/")
            p = log.get("prediction", key)
            query = name, i, p["sql"], p["signal"] == "invalid"
            s = known.setdefault(query, scores[key])
            rows.append(
                dict(
                    dataset=name,
                    question=int(i) + 1,
                    config=preset,
                    answerable=int(s["answerable"]),
                    status=s["status"],
                    correct=int(s["correct"]),
                    refused=int(s["refused"]),
                    family=family_for(name, int(i), s["answerable"]),
                )
            )
        rows.sort(key=lambda r: (r["dataset"], r["question"], r["config"]))
        calls = [r for _, r in log.all("call")]
        path.write_text(report.dump(rows))
        runs = report.read(report.RESULTS / "runs.csv")
        runs.append(
            dict(
                run=args.name,
                date=date.today().isoformat(),
                model=settings["model"],
                scope=args.scope,
                configs=len(settings["configs"]),
                calls=len(calls),
                usd=f"{sum(c['usd'] for c in calls):.4f}",
                sqlite=settings["sqlite"],
                protocol=args.protocol,
            )
        )
        (report.RESULTS / "runs.csv").write_text(report.dump(runs))
    print("Published. Next: python -m ablation.report --write")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "action", choices=("plan", "audit", "generate", "score", "publish")
    )
    parser.add_argument("--configs", nargs="+", choices=RUNNABLE, required=True)
    parser.add_argument(
        "--datasets", nargs="+", choices=datasets.NAMES, default=list(datasets.NAMES)
    )
    parser.add_argument("--scope", choices=("sample", "full"), default="sample")
    parser.add_argument("--model", choices=("simulation", MODEL), default="simulation")
    parser.add_argument("--max-usd", type=float)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--out", type=Path, help="Private folder in runs/")
    parser.add_argument("--source", type=Path, help="SIHRD9 project")
    parser.add_argument("--db", type=Path, help="SIHRD9 database")
    parser.add_argument(
        "--reuse", type=Path, help="Finished collection with the same candidate drafts"
    )
    parser.add_argument(
        "--reuse-repair",
        type=Path,
        help="Reuse P9.1 D.1 and exact full-repair calls for selection",
    )
    parser.add_argument("--name", help="Public name of the run")
    parser.add_argument("--protocol", help="Decision entry registered before the run")
    args = parser.parse_args(argv)
    if "focus-v1" in args.configs and "sihrd9" in args.datasets:
        parser.error("focus-v1 requires SQLite datasets")
    if args.action == "plan":
        n = sum(
            100 if args.scope == "sample" else sum(datasets.SIZES[d])
            for d in args.datasets
        )
        print(f"{n} questions, up to {n * len(args.configs)} answers")
        return
    if args.out is None:
        parser.error("Missing --out")
    if "sihrd9" in args.datasets and not (args.source and args.db):
        parser.error("SIHRD9 needs --source and --db")
    if args.action == "generate" and args.model != "simulation" and not args.max_usd:
        parser.error("Real generation requires --max-usd")
    if args.action == "publish" and not (args.name and args.protocol):
        parser.error("Missing --name or --protocol")
    dict(audit=generate, generate=generate, score=score, publish=publish)[args.action](
        args
    )


if __name__ == "__main__":
    os.umask(0o077)
    main()
