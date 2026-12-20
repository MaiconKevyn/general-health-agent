"""Audit then generate. Checkpoints are private, atomic and resumable."""

import argparse
import hashlib
import concurrent.futures as futures
import os
import sqlite3
import json
import time
import sys
import fcntl
from pathlib import Path

from dotenv import dotenv_values
from openai import OpenAI, APIError, __version__ as sdk_version

from .agent import predict
from .database import schema
from .datasets import load, SIZES
from .prepare import ROOT, RAW, REPOS, digest
from .evaluation import audit_case, scorers


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    )
    tmp.replace(path)


def read(path):
    return json.loads(path.read_text())


def freeze(path, settings):
    if path.exists():
        if read(path) != settings:
            raise ValueError(f"{path} differs. Use a new run directory.")
    else:
        save(path, settings)


def fingerprint(cases):
    files = {c.db for c in cases}
    sources = {
        "spider": ["spider_data/dev.json", "spider_data/dev_gold.sql"],
        "bird": ["bird.jsonl"],
        "ehrsql": [
            f"ehrsql/data/mimic_iv/valid/{n}.json" for n in ("data", "label", "answer")
        ],
    }
    for dataset in {c.dataset for c in cases}:
        files.update(RAW / p for p in sources[dataset])
    files.update(
        Path(__file__).parent / name
        for name in ("datasets.py", "database.py", "evaluation.py")
    )
    return {
        "sha256": {str(p.relative_to(ROOT)): digest(p) for p in sorted(files)},
        "sqlite": sqlite3.sqlite_version,
        "revisions": {k: v[1] for k, v in REPOS.items()},
        "python": sys.version.split()[0],
        "cases": [c.key for c in cases],
    }


def validate(folder, items):
    scorers()
    snapshot = fingerprint(items)
    freeze(folder / "dataset.json", snapshot)
    audit = folder / "audit.json"
    if audit.exists():
        rows = read(audit)
    else:
        with futures.ThreadPoolExecutor(5) as pool:
            rows = list(pool.map(audit_case, items))
        save(audit, rows)
    problems = [r for r in rows if r.get("error") or r.get("mismatch")]
    if problems or [r["key"] for r in rows] != snapshot["cases"]:
        raise ValueError(f"Invalid gold. Inspect {audit}: {len(problems)} problems")
    print(
        f"Audit OK: {len(rows)} cases, {sum(r['answerable'] for r in rows)} SQL",
        flush=True,
    )


def generate(folder, items, model, key, workers, evidence, variant="a"):
    cfg = {
        "model": model,
        "sdk": sdk_version,
        "evidence": evidence,
        "agent": digest(Path(__file__).with_name("agent.py")),
        "audit": digest(folder / "audit.json"),
        "dataset": digest(folder / "dataset.json"),
    }
    if variant in ("b", "b1", "b2", "c1", "c2", "c3"):
        import pydantic

        cfg.update(
            variant=variant,
            pydantic=pydantic.__version__,
            linking={
                p.name: digest(p)
                for p in sorted(Path(__file__).with_name("linking").glob("*.py"))
            },
            runner=digest(Path(__file__)),
        )
    elif variant != "a":
        raise ValueError("Unknown baseline")
    generator = predict
    if variant == "b1":
        from .output import predict as generator

        cfg["output"] = digest(Path(__file__).with_name("output.py"))
    elif variant == "c1":
        from .projection import predict as generator

        cfg["output"] = digest(Path(__file__).with_name("output.py"))
        cfg["projection"] = digest(Path(__file__).with_name("projection.py"))
    elif variant == "c2":
        from .ranking import predict as generator

        for module in ("output", "ranking", "sql_only"):
            cfg[module] = digest(Path(__file__).with_name(module + ".py"))
    elif variant == "c3":
        from .combined import predict as generator

        from .combined import INSTRUCTIONS

        for module in ("output", "projection", "ranking", "sql_only", "combined"):
            cfg[module] = digest(Path(__file__).with_name(module + ".py"))
        cfg["instructions_sha256"] = hashlib.sha256(INSTRUCTIONS.encode()).hexdigest()
    elif variant == "b2":
        from .planning import PlannedQuery, predict as generator

        cfg["planning"] = digest(Path(__file__).with_name("planning.py"))
    config = folder / "config.json"
    # Accept only complete historical runs. Never append to a different runner.
    historical = {
        "c2": "da8204fd86498d84958b878ae4815943dd32b29241857ad3e9a2b981ae28193a",
        "c1": "c127246c0ed783697117a40c9707e72959a5ee1bf2f945f35eb47f62b7aeb80a",
        "b1": "9a439491440f3c1adc50a43edee9f38923721c7177b096aa3ded1c57e4110413",
        "b": "ace2f5de68be1d61e8cf4a50d812b6b459a5712e57ac9ffe2266f1ee1f190495",
        "b2": "f3ceeab00e3d4ab1dadaabfbd025033cfd77b4e907731f69fc42b19cc780c863",
    }
    if variant in historical and config.exists():
        previous_runner = read(config).get("runner")
        if previous_runner == historical[variant] and all(
            (folder / "predictions" / f"{c.key}.json").exists() for c in items
        ):
            cfg["runner"] = previous_runner
    freeze(config, cfg)
    out = folder / "predictions"
    out.mkdir(exist_ok=True)
    pending = []
    for case in items:
        path = out / f"{case.key}.json"
        if not path.exists():
            pending.append(case)
            continue
        previous = read(path)
        if previous.get("key") != case.key or (
            "sql" not in previous and not previous.get("invalid")
        ):
            raise ValueError(f"Invalid checkpoint {path}. Inspect it before resuming.")
        if variant in ("b1", "c1", "c2", "c3") and (
            "plan" in previous
            or (
                not previous.get("invalid")
                and previous["sql"] is not None
                and (
                    not isinstance(previous["sql"], str) or not previous["sql"].strip()
                )
            )
        ):
            label = {"b1": "B.1", "c1": "C.1", "c2": "C.2", "c3": "C.3"}[variant]
            raise ValueError(f"Invalid {label} checkpoint {path}")
        if variant == "b2" and not previous.get("invalid"):
            PlannedQuery.model_validate(
                {k: previous[k] for k in ("plan", "sql") if k in previous}
            )
    if not pending:
        print("All predictions already saved.")
        return
    ddls = {db: schema(db) for db in {c.db for c in pending}}
    contexts = {}
    if variant in ("b", "b1", "b2", "c1", "c2", "c3"):
        from .linking.context import ContextBuilder

        contexts = {db: ContextBuilder.from_database(db) for db in sorted(ddls)}
    with OpenAI(api_key=key, max_retries=3, timeout=100) as client:

        def one(c):
            hint = c.evidence if evidence else None
            if variant in ("b", "b1", "b2", "c1", "c2", "c3"):
                hint = contexts[c.db].build(c.question, hint)
            try:
                pred = generator(
                    client,
                    model,
                    ddls[c.db],
                    c.question,
                    c.reference_time,
                    hint,
                )
            except APIError as exc:
                raise RuntimeError(
                    f"{c.key}: {type(exc).__name__} {getattr(exc, 'status_code', None)} {getattr(exc, 'code', None)}"
                ) from None
            if variant in ("b", "b1", "b2", "c1", "c2", "c3"):
                pred["linked_columns"] = (
                    len(hint["candidate_database_values"])
                    if isinstance(hint, dict)
                    else 0
                )
            save(out / f"{c.key}.json", dict(pred, key=c.key))

        start = time.monotonic()
        print(f"{len(pending)} pending with {model}", flush=True)
        one(pending[0])
        # Stop at the first failing batch. Never count provider errors as abstentions.
        with futures.ThreadPoolExecutor(workers) as pool:
            for i in range(1, len(pending), workers * 4):
                batch = pending[i : i + workers * 4]
                list(pool.map(one, batch))
                print(
                    f"{i + len(batch)}/{len(pending)} {batch[-1].dataset} {time.monotonic() - start:.1f}s",
                    flush=True,
                )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["audit", "run"])
    parser.add_argument("--out", type=Path)
    parser.add_argument(
        "--variant", choices=["a", "b", "b1", "b2", "c1", "c2", "c3"], default="a"
    )
    parser.add_argument("--datasets", nargs="+", choices=SIZES, default=list(SIZES))
    parser.add_argument("--limit", type=int, help="Per dataset, for smoke tests")
    parser.add_argument("--model")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument(
        "--evidence", action="store_true", help="Separate BIRD experiment"
    )
    args = parser.parse_args()
    if args.out is None:
        args.out = ROOT / (
            f"runs/baseline-{args.variant}" if args.variant != "a" else "runs/baseline"
        )
    if (
        args.workers < 1
        or (args.limit is not None and args.limit < 1)
        or len(set(args.datasets)) != len(args.datasets)
    ):
        parser.error("Invalid limit, workers or repeated dataset")
    items = [c for name in args.datasets for c in load(name)[: args.limit]]
    args.out.mkdir(exist_ok=True, parents=True)
    with (args.out / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error(f"A run already has exclusive access to {args.out}")
        validate(args.out, items)
        if args.action == "run":
            env = {**dotenv_values(ROOT / ".env"), **os.environ}
            if not env.get("OPENAI_API_KEY"):
                parser.error("Set OPENAI_API_KEY")
            generate(
                args.out,
                items,
                args.model or env.get("SQL_MODEL") or "gpt-6-luna",
                env["OPENAI_API_KEY"],
                args.workers,
                args.evidence,
                args.variant,
            )


if __name__ == "__main__":
    main()
