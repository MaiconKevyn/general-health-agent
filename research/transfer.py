"""Frozen external EHRSQL test runs, separate from the development pipeline."""

import argparse
import ast
import concurrent.futures
from contextlib import closing
import fcntl
import hashlib
import os
import re
import subprocess
import unicodedata

from dotenv import dotenv_values
from healthbench.database import connect, execute
from healthbench.datasets import Case
from healthbench.prepare import ROOT, RAW, digest
from healthbench.run import freeze, generate, read, save

STUDY = ROOT / "experiments/2026-12-19-transfer"
RUN = ROOT / "runs/transfer-2026-12-19"
DATA = RAW / "ehrsql22"
REF = RAW / "ehrsql/data/mimic_iv/valid/annotated.json"
VERSION = "01241a3c55bda895561c76923251ea2421d2e892"
CLOCK = "2105-12-31 23:59:00"
VARIANTS = ("a", "b", "b1", "b2", "c1", "c2", "c3")
SIZES = {"eicu": (1792, 1204), "mimic_iii": (1786, 1198)}
DRIVE = {
    "eicu": "1JG9DUdeJeuIXShK6DdEJ61NEyPiaGEKZ",
    "mimic_iii": "17FkHhaQrmSz5-W2b7WEy90duKfvjBn5x",
}
HASH = {
    "eicu.sqlite": "603463940a791912f9c552c31d65eace0657dbc5fe576ff0730b458d140f6f3e",
    "mimic_iii.sqlite": "a5d6041a3f6e9d09de7236d763d459b3480de3a10ef058812ab709a9743b908a",
    "dataset/ehrsql/eicu/test.json": "64dae91d50ab88140b10e994cb0f690286e8b62272101f9d911e75a588e757fa",
    "dataset/ehrsql/mimic_iii/test.json": "fdf73447c55a18c0ea201d8a19cdf645539715add49046d41fa394d3acfe51f3",
    "evaluate.py": "564ee38626c07d2dcbdad7f6d61b4f2bf77f43adbba3bae79bb7fcf57254b4c1",
}


def prepare():
    for file, expected in HASH.items():
        path = DATA / file
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://raw.githubusercontent.com/glee4810/EHRSQL/{VERSION}/{file}"
            if path.suffix == ".sqlite":
                url = f"https://drive.usercontent.google.com/download?id={DRIVE[path.stem]}&export=download&confirm=t"
            tmp = path.with_suffix(".download")
            subprocess.run(
                ["curl", "-fsSL", "--retry", "3", url, "-o", str(tmp)], check=True
            )
            if digest(tmp) != expected:
                raise ValueError(file)
            tmp.replace(path)
    verify()


def verify():
    for file, expected in HASH.items():
        if digest(DATA / file) != expected:
            raise ValueError(f"Changed source: {file}")
    if (
        digest(REF)
        != "9d6bd4d6cadb50975c1aabf0d1dfb9c183ed391dcf086d7c9958dec95ac46ccb"
    ):
        raise ValueError("Different MIMIC-IV reference")
    for line in (STUDY / "agent.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if digest(ROOT / name) != expected:
            raise ValueError(f"Changed module: {name}")


def scorer():
    # Only the pinned pure functions, never the upstream database executor.
    src = DATA / "evaluate.py"
    if digest(src) != HASH["evaluate.py"]:
        raise ValueError("Scorer changed")
    defs = [
        node
        for node in ast.parse(src.read_text()).body
        if isinstance(node, ast.FunctionDef)
        and node.name in ("post_process_sql", "process_answer")
    ]
    scope = {"re": re}
    exec(compile(ast.Module(body=defs, type_ignores=[]), str(src), "exec"), scope)
    return scope["post_process_sql"], scope["process_answer"]


def norm(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def load():
    families = {
        norm(x["template"]) for x in read(REF) if x["query"] not in ("null", None)
    }
    items = []
    groups = {}
    for db, (total, ans) in SIZES.items():
        rows = read(DATA / f"dataset/ehrsql/{db}/test.json")
        if (
            len(rows) != total
            or len({r["id"] for r in rows}) != total
            or sum(not r["is_impossible"] for r in rows) != ans
        ):
            raise ValueError(f"Invalid counts: {db}")
        for i, r in enumerate(rows, 1):
            impossible = r["is_impossible"]
            if (
                r["split"] != "test"
                or r["db_id"] != db
                or not r["question"].strip()
                or not r["query"].strip()
                or impossible is not (r["query"] == "null")
            ):
                raise ValueError(f"Bad label: {db} {i}")
            c = Case(
                db,
                str(i),
                DATA / f"{db}.sqlite",
                r["question"],
                None if impossible else r["query"],
                CLOCK,
            )
            items.append(c)
            if not impossible:
                tag = norm(r["q_tag"])
                groups[c.key] = (tag, tag in families)
    return items, groups


def answer_hash(string):
    return hashlib.sha256(string.encode()).hexdigest()


def audit(items):
    post, process = scorer()
    for db in SIZES:
        with closing(connect(DATA / f"{db}.sqlite")) as conn:
            if conn.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError(db)

    def check(c):
        r = {"key": c.key, "answerable": c.gold is not None}
        if c.gold is None:
            return r
        try:
            sql = post(c.gold, current_time=CLOCK)
            rows = execute(c.db, sql, 60)
            value = process(rows)
            # Independent read connection and materialisation of the official first 100.
            with closing(connect(c.db)) as conn:
                again = conn.execute(sql).fetchmany(100)
            if value != str(sorted(map(str, again))):
                raise ValueError("Reference differs on second execution")
            r.update(
                rows=len(rows),
                empty=not rows,
                all_null=bool(rows) and all(v is None for row in rows for v in row),
                result=answer_hash(value),
            )
        except Exception as e:
            r["error"] = str(e)
        return r

    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        rows = list(pool.map(check, items))
    save(RUN / "review.json", rows)
    for name in SIZES:
        sub = [r for r in rows if r["key"].startswith(name + "-")]
        print(
            name,
            len(sub),
            {
                k: sum(bool(r.get(k)) for r in sub)
                for k in ("answerable", "error", "empty", "all_null")
            },
            "over100",
            sum(r.get("rows", 0) > 100 for r in sub),
        )
    if any("error" in r for r in rows):
        raise ValueError("Gold audit failed")
    freeze(RUN / "audit.json", rows)
    print("audit sha256", digest(RUN / "audit.json"))


def validated(items):
    verify()
    audit_path = RUN / "audit.json"
    if digest(audit_path) != (STUDY / "audit.sha256").read_text().strip():
        raise ValueError("Unapproved audit")
    rows = read(audit_path)
    for c, r in zip(items, rows, strict=True):
        if (
            c.key != r["key"]
            or "error" in r
            or (c.gold is not None) != r["answerable"]
            or bool(r.get("result")) != r["answerable"]
        ):
            raise ValueError(c.key)
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "audit", "run"])
    p.add_argument("--variant", choices=VARIANTS)
    p.add_argument("--workers", type=int, default=16, choices=range(1, 17))
    args = p.parse_args()
    os.umask(0o077)
    RUN.mkdir(exist_ok=True, parents=True)
    if args.action == "prepare":
        return prepare()
    verify()
    items, _ = load()
    if args.action == "audit":
        return audit(items)
    if not args.variant:
        p.error("Missing --variant")
    rows = validated(items)
    folder = RUN / args.variant
    folder.mkdir(exist_ok=True)
    with (folder / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(folder / "audit.json", rows)
        freeze(
            folder / "dataset.json",
            {"inputs": HASH, "clock": CLOCK, "cases": [c.key for c in items]},
        )
        key = ({**dotenv_values(ROOT / ".env"), **os.environ})["OPENAI_API_KEY"]
        generate(folder, items, "gpt-6-luna", key, args.workers, False, args.variant)


if __name__ == "__main__":
    main()
