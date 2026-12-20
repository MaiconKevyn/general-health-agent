"""Local SIHRD9 pilot. Only the generate command talks to loopback Ollama."""

import argparse
import fcntl
import json
import random
import re
from pathlib import Path

from healthbench import agent, combined, ollama
from healthbench.linking.context import ContextBuilder
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from . import sihrd9 as sih
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-20-qwen14"
MODEL = ollama.DEFAULT_MODEL
PIN = "9ec8897f747e246e970bc5cfdda85d22f1123dc2e3d34978a010a75968716849"
ARMS = ("zero", "json", "a", "c3")
# Adapted from the prompt illustrated in Fonseca et al., SBBD 2026, Fig. 2.
ZERO = "You are an expert SQL assistant. Use the schema below to answer the user's question with one valid DuckDB query. "
RAW = "Return only the SQL, with no explanation or Markdown."
STRUCTURED = 'Return only a JSON object with the key "sql" containing the SQL, with no explanation or Markdown.'


def sample(cases):
    rng = random.Random(42)
    groups = [
        rng.sample([i for i, c in enumerate(cases) if c["difficulty"] == level], 5)
        for level in sih.LEVELS
    ]
    return [i for block in zip(*groups, strict=True) for i in block]


def order(position):
    j = position % len(ARMS)
    return ARMS[j:] + ARMS[:j]


def db_receipt(db):
    stat = db.stat()
    return dict(
        size=stat.st_size,
        mtime=stat.st_mtime_ns,
        sha256=(sih.STUDY / "database.sha256").read_text().strip(),
    )


def prepare(out, db, cases):
    audit = (out / "audit.log").read_text()
    if (
        "Resultados conferidos com gold_v32.json." not in audit
        or "400 referências executadas." not in audit
    ):
        raise ValueError("Run the full SIHRD9 v3.2 reference audit first")
    info = db_receipt(db)
    if digest(db) != info["sha256"] or info != db_receipt(db):
        raise ValueError("Database mismatch")
    catalog = out / "catalog.sqlite"
    if catalog.exists():
        raise FileExistsError(catalog)
    with sih.connect(db) as con:
        ddl = sih.catalog(con, catalog)
    context = ContextBuilder.from_database(catalog)
    jobs = []
    indices = sample(cases)
    for i in indices:
        question = cases[i]["question"]
        jobs.append(dict(question=question, evidence=context.build(question)))
    save(out / "jobs.json", dict(ddl=ddl, jobs=jobs))
    freeze(
        out / "pilot.json",
        dict(
            db=info,
            indices=indices,
            protocol=digest(STUDY / "protocol.md"),
            files={
                name: digest(out / name)
                for name in ("catalog.sqlite", "audit.log", "jobs.json")
            },
        ),
    )
    print(
        "Prepared",
        len(jobs),
        "items,",
        sum(bool(j["evidence"]) for j in jobs),
        "with candidate values",
    )


def verify(out, db, cases):
    meta = read(out / "pilot.json")
    if (
        meta["indices"] != sample(cases)
        or meta["db"] != db_receipt(db)
        or meta["protocol"] != digest(STUDY / "protocol.md")
    ):
        raise ValueError("Changed sample, database or protocol")
    for name, key in meta["files"].items():
        if digest(out / name) != key:
            raise ValueError("Changed prepared inputs")
    return meta["indices"]


def prompt(arm, ddl, question, evidence):
    if arm in ("zero", "json"):
        system = ZERO + (RAW if arm == "zero" else STRUCTURED) + "\n### Schema\n" + ddl
        return [
            {"role": "system", "content": system},
            {"role": "user", "content": question},
        ]
    if arm not in ("a", "c3"):
        raise ValueError("Unknown arm")
    messages = agent.messages(ddl, question, evidence=evidence if arm == "c3" else None)
    system = agent.SYSTEM + (combined.INSTRUCTIONS if arm == "c3" else "")
    messages[0]["content"] = system.replace("SQLite", "DuckDB")
    return messages


def decode(arm, record):
    text = record["text"].strip()
    if record["finish_reason"] != "stop" or not text:
        return dict(sql=None, invalid=True)
    if arm == "zero":
        fence = re.fullmatch(r"```(?:sql|duckdb)?\s*\n(.*?)\n?```", text, re.I | re.S)
        sql = fence[1].strip() if fence else text
        return dict(sql=sql or None, invalid=not sql, fence=bool(fence))
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict) and data.keys() == {"sql"}:
        sql = data["sql"]
        if sql is None or (isinstance(sql, str) and sql.strip()):
            return dict(sql=sql, invalid=False)
    return dict(sql=None, invalid=True)


def check_model():
    tags = ollama.request("tags")["models"]
    if not any(t["name"] == MODEL and t["digest"] == PIN for t in tags):
        raise ValueError("Expected pinned local 14B-Instruct Q4_K_M")


def generate(out):
    check_model()
    client = ollama.Ollama(MODEL)
    cfg = dict(
        model=MODEL,
        digest=PIN,
        options=ollama.OPTIONS,
        version=ollama.request("version")["version"],
        pilot=digest(out / "pilot.json"),
        sources={
            p.name: digest(p)
            for p in [
                Path(__file__),
                Path(ollama.__file__),
                Path(agent.__file__),
                Path(combined.__file__),
                ROOT / "healthbench/output.py",
                ROOT / "healthbench/projection.py",
                ROOT / "healthbench/ranking.py",
            ]
        },
    )
    freeze(out / "generation.json", cfg)
    data = read(out / "jobs.json")
    folder = out / "predictions"
    folder.mkdir(exist_ok=True)
    for i, job in enumerate(data["jobs"]):
        for arm in order(i):
            path = folder / f"{i}-{arm}.json"
            if path.exists():
                continue
            check_model()
            messages = prompt(arm, data["ddl"], **job)
            schema = None if arm == "zero" else agent.FORMAT["json_schema"]["schema"]
            record = client.complete(messages, schema)
            save(path, dict(**record, **decode(arm, record), arm=arm, position=i))
            print(
                i + 1,
                arm,
                record["usage"]["eval_count"],
                record["elapsed_s"],
                record["finish_reason"],
                flush=True,
            )
    check_model()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for arg in ("source", "db", "out"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    out = private(args.out)
    with (out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = sih.inputs(args.source)
        if args.action == "prepare":
            prepare(out, args.db, cases)
            return
        indices = verify(out, args.db, cases)
        if args.action == "generate":
            generate(out)
        else:
            from .qwen_score import score

            score(out, args.db, args.source, [cases[i] for i in indices])


if __name__ == "__main__":
    main()
