"""Paired local replication of E and F using the frozen Luna inputs."""

import argparse
import fcntl
from hashlib import sha256
from pathlib import Path
import random

from healthbench import combined, inference as planner, ollama
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import discovery, inference, semantics, sihrd9 as sih
from . import qwen_pilot as pilot
from .qwen400 import schedule as questions
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-qwen-ef"
STUDIES = (discovery, inference, semantics)
ARMS = tuple(a for m in STUDIES for a in m.VARIANTS)
SEED = 20261221
VERSION = "0.40.25"


def schedule(cases):
    rng = random.Random(SEED)
    for i in questions(cases):
        for arm in rng.sample(ARMS, len(ARMS)):
            yield i, arm


def contexts(folders, base, cases):
    ddl = read(base / "schema.json")["ddl"]
    data = {}
    for mod, path in zip(STUDIES, folders, strict=True):
        schema, jobs = mod.load(path)
        cfg = read(path / "config.json")
        published = read(mod.STUDY / "receipts.json")
        if (
            schema != ddl
            or cfg["control"] != digest(base / "config.json")
            or cfg["jobs"] != published["contexts"]
            or set(jobs) != set(mod.VARIANTS)
        ):
            raise ValueError("Changed historical context")
        for arm, items in jobs.items():
            for job, case in zip(items, cases, strict=True):
                if (
                    set(job) != {"question", "evidence"}
                    or job["question"] != case["question"]
                ):
                    raise ValueError("Misaligned context")
            data[arm] = items
    return ddl, data


def configure(args, cases):
    out = args.out
    sih.verify(args.base, args.db)
    audit = (out / "audit.log").read_text()
    if (
        "400 referências executadas." not in audit
        or "Resultados conferidos com gold_v32.json." not in audit
        or digest(out / "audit.log") != digest(args.base / "audit.log")
    ):
        raise ValueError("Audit required")
    if digest(args.source / "knowledge/sihrd9.yaml") != semantics.DOCUMENT:
        raise ValueError("Dictionary changed")
    if (
        args.action == "prepare"
        and digest(args.db) != (sih.STUDY / "database.sha256").read_text().strip()
    ):
        raise ValueError("Database mismatch")
    folders = (args.e, args.f, args.f456)
    ddl, data = contexts(folders, args.base, cases)
    cfg = dict(
        model=pilot.MODEL,
        pin=pilot.PIN,
        version=VERSION,
        options=ollama.OPTIONS,
        seed=SEED,
        base=digest(args.base / "config.json"),
        contexts=[digest(p / "config.json") for p in folders],
        protocol=digest(STUDY / "protocol.md"),
        sources={
            p.name: digest(p)
            for p in (
                Path(__file__),
                Path(ollama.__file__),
                Path(pilot.__file__),
                ROOT / "research/qwen400.py",
            )
        },
    )
    if args.action == "prepare":
        if (out / "predictions").exists():
            raise ValueError("Use a fresh folder")
        freeze(out / "config.json", cfg)
        print(len(data), "arms", sum(len(v) for v in data.values()), "verified inputs")
    elif read(out / "config.json") != cfg:
        raise ValueError("Changed run configuration")
    return ddl, data


def predict(client, ddl, job, arm):
    if arm in discovery.VARIANTS:
        record = combined.predict(sih.dialect_client(client), pilot.MODEL, ddl, **job)
    elif arm in inference.VARIANTS or arm in semantics.VARIANTS:
        record = planner.predict(
            client,
            pilot.MODEL,
            ddl,
            **job,
            variant="f3" if arm in semantics.VARIANTS else arm,
            dialect="DuckDB",
        )
    else:
        raise ValueError("Unknown variant")
    return dict(**record, stop=client.last["finish_reason"])


def validate(record, i, arm):
    if (
        record["model"] != pilot.MODEL
        or record["tier"] != "local"
        or record["arm"] != arm
        or record["ordinal"] != i
        or not record.get("invalid")
        and ("sql" not in record or record["stop"] != "stop")
    ):
        raise ValueError("Unexpected response")
    if record["usage"]["prompt_eval_count"] >= ollama.OPTIONS["num_ctx"]:
        raise ValueError("Context limit reached")


def path_for(out, i, arm):
    return out / "predictions" / arm / f"{i}.json"


def inventory(out, cases):
    hashes = {arm: sha256() for arm in ARMS}
    for i, arm in schedule(cases):
        path = path_for(out, i, arm)
        validate(read(path), i, arm)
        hashes[arm].update(digest(path).encode())
    return {arm: h.hexdigest() for arm, h in hashes.items()}


def generate(out, cases, ddl, data):
    pilot.check_model()
    client = ollama.Ollama(pilot.MODEL)
    if ollama.request("version")["version"] != VERSION:
        raise ValueError("Unexpected Ollama version")
    for arm in ARMS:
        (out / "predictions" / arm).mkdir(parents=True, exist_ok=True)
    for n, (i, arm) in enumerate(schedule(cases), 1):
        path = path_for(out, i, arm)
        if path.exists():
            validate(read(path), i, arm)
            continue
        pilot.check_model()
        pred = predict(client, ddl, data[arm][i], arm)
        record = dict(**pred, ordinal=i, arm=arm)
        freeze(path, record)
        validate(record, i, arm)
        print(
            n,
            arm,
            record["stop"],
            record["elapsed_s"],
            record["usage"]["prompt_eval_count"],
            record["usage"]["eval_count"],
            flush=True,
        )
    pilot.check_model()
    freeze(out / "responses.json", inventory(out, cases))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("out", "base", "source", "db", "e", "f", "f456"):
        p.add_argument("--" + key, type=Path, required=True)
    args = p.parse_args()
    args.out = private(args.out)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = sih.inputs(args.source)
        ddl, data = configure(args, cases)
        if args.action == "generate":
            generate(args.out, cases, ddl, data)
        elif args.action == "score":
            from .qwen_ef_score import score

            score(args, cases)


if __name__ == "__main__":
    main()
