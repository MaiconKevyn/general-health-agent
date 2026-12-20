"""D.1 online question and offline materialization of the same single response."""

import argparse
import hashlib
import time
from pathlib import Path

import sqlglot

from . import combined, grounding
from .database import execute, schema
from .datasets import load, SIZES
from .linking.context import ContextBuilder
from .prepare import digest
from .run import read, freeze, save, validate


def ask(client, model, db, question, reference_time=None):
    evidence = ContextBuilder.from_database(db).build(question)
    pred = combined.predict(
        client, model, schema(db), question, reference_time, evidence
    )
    if pred.get("invalid"):
        raise ValueError("Invalid model output")
    result = grounding.apply(db, pred)
    sql = result["sql"]
    return dict(
        sql=sql,
        raw_sql=result["raw_sql"],
        grounding=result["grounding"],
        status="executed" if sql else "abstained",
        rows=execute(db, sql) if sql else [],
    )


def configuration(raw):
    if (
        raw.get("variant") != "c3"
        or raw["instructions_sha256"]
        != hashlib.sha256(combined.INSTRUCTIONS.encode()).hexdigest()
    ):
        raise ValueError("Expected the C.3 generation protocol")
    return dict(
        raw,
        variant="d1",
        grounding=digest(Path(grounding.__file__)),
        d1=digest(Path(__file__)),
        sqlglot=sqlglot.__version__,
    )


def materialize(source, out, wait):
    if source.resolve() == out.resolve():
        raise ValueError("Keep the raw control separate")
    source_cfg = read(source / "config.json")
    cfg = configuration(source_cfg)
    keys = read(source / "dataset.json")["cases"]
    items = {
        c.key: c
        for d in SIZES
        if any(k.startswith(d + "-") for k in keys)
        for c in load(d)
    }
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    for name in ("audit", "dataset"):
        f = source / f"{name}.json"
        if digest(f) != cfg[name]:
            raise ValueError(f"Changed {name}")
        freeze(out / f.name, read(f))
    validate(out, [items[k] for k in keys])
    freeze(out / "config.json", cfg)
    (out / "predictions").mkdir(exist_ok=True)
    deadline = time.monotonic() + wait
    for key in keys:
        path = source / "predictions" / (key + ".json")
        while not path.exists():
            if time.monotonic() >= deadline:
                raise ValueError(f"Missing raw prediction {key}")
            time.sleep(1)
        target = out / "predictions" / path.name
        raw = read(path)
        if (
            raw["key"] != key
            or "plan" in raw
            or "grounding" in raw
            or ("sql" not in raw and not raw.get("invalid"))
        ):
            raise ValueError(f"Invalid C.3 record at {key}")
        if target.exists():
            previous = read(target)
            if (
                previous.get("source_sha256") != digest(path)
                or "grounding" not in previous
            ):
                raise ValueError(f"Changed source or checkpoint at {key}")
            continue
        result = grounding.apply(items[key].db, raw)
        save(target, dict(result, source_sha256=digest(path)))
    print(f"D.1 validated {len(keys)} responses locally")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    batch = sub.add_parser("validate")
    batch.add_argument("--source", type=Path, required=True)
    batch.add_argument("--out", type=Path, required=True)
    batch.add_argument("--wait", type=int, default=0)
    online = sub.add_parser("ask")
    online.add_argument("db", type=Path)
    online.add_argument("question")
    online.add_argument("--reference-time")
    online.add_argument("--model", default="gpt-6-luna")
    args = parser.parse_args()
    if args.action == "validate":
        return materialize(args.source, args.out, args.wait)
    import json
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    with OpenAI(max_retries=3, timeout=100) as client:
        print(
            json.dumps(
                ask(client, args.model, args.db, args.question, args.reference_time),
                ensure_ascii=False,
                default=str,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
