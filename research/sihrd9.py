"""SIHRD9 v3.2 adapter. Only generate sends authorized prompts to the provider."""

import argparse
import fcntl
import hashlib
import os
import sqlite3
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

from dotenv import dotenv_values
from openai import OpenAI, APIError

from healthbench import combined
from healthbench.agent import SYSTEM
from healthbench.linking.context import ContextBuilder
from healthbench.linking.profiler import quote
from healthbench.prepare import ROOT, digest
from healthbench.run import read, save, freeze
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-20-sihrd9"
MODEL = "gpt-6-luna"
LEVELS = ("facil", "media", "dificil", "muito_dificil")
# Only these public lookup tables may supply vocabulary to the original linker.
LOOKUPS = frozenset(
    """
car_int cbor cid cid_manuais complexidade contraceptivos especialidade etnia
instrucao marca_uti municipios nacionalidade procedimentos procedimentos_manuais
raca_cor sexo vincprev
""".split()
)
TABLES = LOOKUPS | {
    "hospital",
    "internacao",
    "internacao_procedimento",
    "tempo",
    "socioeconomico",
}


def connect(path):
    import duckdb

    return duckdb.connect(
        str(path),
        read_only=True,
        config={
            "enable_external_access": False,
            "threads": 4,
            "memory_limit": "4GB",
            "allow_unsigned_extensions": False,
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
        },
    )


def catalog(db, path, allowed=TABLES, public=LOOKUPS):
    if not public <= allowed:
        raise ValueError("Unexpected dictionary")
    ddl = []
    with closing(sqlite3.connect(path)) as mirror, mirror:
        for table in sorted(allowed):
            fields = db.execute(
                """SELECT column_name, data_type FROM information_schema.columns
                WHERE table_schema='main' AND table_name=? ORDER BY ordinal_position""",
                [table],
            ).fetchall()
            if not fields:
                raise ValueError("Missing authorized table")
            columns = ", ".join(f"{quote(k)} {t}" for k, t in fields)
            relation = quote(table)
            statement = f"CREATE TABLE {relation} ({columns})"
            ddl.append(statement + ";")
            if table in public:
                mirror.execute(statement)
                rows = db.execute(f"SELECT * FROM main.{relation}").fetchall()
                marks = ", ".join("?" for _ in fields)
                mirror.executemany(f"INSERT INTO {relation} VALUES ({marks})", rows)
    return "\n".join(ddl)


def dialect_client(client):
    # Adapt just the system message, keeping the frozen C.3 request and decoder.
    def create(**kwargs):
        system = kwargs["messages"][0]
        if system != {"role": "system", "content": SYSTEM + combined.INSTRUCTIONS}:
            raise ValueError("Generation protocol changed")
        system["content"] = system["content"].replace("SQLite", "DuckDB")
        return client.chat.completions.create(**kwargs)

    return SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=create))
    )


def inputs(source):
    import yaml

    for line in (STUDY / "inputs.sha256").read_text().splitlines():
        expected, name = line.split()
        if digest(source / name) != expected:
            raise ValueError(f"Input changed: {name}")
    cases = yaml.safe_load((source / "eval/sihrd9_v32.yaml").read_text())["cases"]
    if len({c["id"] for c in cases}) != 400 or Counter(
        c["difficulty"] for c in cases
    ) != dict.fromkeys(LEVELS, 100):
        raise ValueError("Incomplete v3.2")
    return cases


def prepare(out, db_path, cases):
    audit = (out / "audit.log").read_text()
    if (
        "Resultados conferidos com gold_v32.json." not in audit
        or "400 referências executadas." not in audit
    ):
        raise ValueError("Run eval.run_eval --validar first")
    if digest(db_path) != (STUDY / "database.sha256").read_text().strip():
        raise ValueError("Unexpected database")
    path = out / "catalog.sqlite"
    if path.exists():
        raise FileExistsError(path)
    with connect(db_path) as db:
        ddl = catalog(db, path)
    freeze(out / "schema.json", {"ddl": ddl})
    builder = ContextBuilder.from_database(path)
    jobs = [
        {"question": c["question"], "evidence": builder.build(c["question"])}
        for c in cases
    ]
    freeze(out / "jobs.json", jobs)
    info = db_path.stat()
    freeze(
        out / "config.json",
        dict(
            model=MODEL,
            size=info.st_size,
            mtime=info.st_mtime_ns,
            files={
                k: digest(out / k)
                for k in ("catalog.sqlite", "schema.json", "jobs.json", "audit.log")
            },
            generator=digest(Path(__file__)),
            prompt=hashlib.sha256(
                (SYSTEM + combined.INSTRUCTIONS).replace("SQLite", "DuckDB").encode()
            ).hexdigest(),
        ),
    )
    print(
        len(jobs), "questions,", sum(bool(j["evidence"]) for j in jobs), "with evidence"
    )


def verify(out, db_path):
    cfg = read(out / "config.json")
    info = db_path.stat()
    if (info.st_size, info.st_mtime_ns) != (cfg["size"], cfg["mtime"]) or cfg[
        "generator"
    ] != digest(Path(__file__)):
        raise ValueError("Changed database or generator")
    for k, v in cfg["files"].items():
        if digest(out / k) != v:
            raise ValueError("Changed prepared inputs")


def generate(out, workers):
    folder = out / "predictions"
    folder.mkdir(exist_ok=True)
    ddl = read(out / "schema.json")["ddl"]
    jobs = read(out / "jobs.json")
    key = os.environ.get("OPENAI_API_KEY") or dotenv_values(ROOT / ".env").get(
        "OPENAI_API_KEY"
    )
    todo = [(i, j) for i, j in enumerate(jobs) if not (folder / f"{i}.json").exists()]

    def run(item):
        i, j = item
        pred = combined.predict(adapter, MODEL, ddl, **j)
        save(folder / f"{i}.json", dict(pred, ordinal=i))
        if pred["model"] != MODEL:
            raise ValueError("Unexpected model")

    if not todo:
        return
    print(len(todo), "pending", flush=True)
    with OpenAI(api_key=key, timeout=100, max_retries=3) as client:
        adapter = dialect_client(client)
        run(todo[0])
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(run, item) for item in todo[1:]]
            try:
                for n, f in enumerate(as_completed(futures), 2):
                    f.result()
                    if n % 20 == 0:
                        print(n, "of", len(todo), flush=True)
            except BaseException:
                for f in futures:
                    f.cancel()
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    out = private(args.out)
    with (out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = inputs(args.source)
        if args.action == "prepare":
            prepare(out, args.db, cases)
            return
        verify(out, args.db)
        if args.action == "generate":
            start = time.monotonic()
            try:
                generate(out, args.workers)
            except APIError as exc:
                raise SystemExit(
                    f"API error: {type(exc).__name__} {exc.code}"
                ) from None
            finally:
                print("Elapsed seconds", round(time.monotonic() - start, 2))
        else:
            from .sihrd9_score import score

            score(out, args.source, args.db, cases)


if __name__ == "__main__":
    main()
