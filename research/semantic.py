"""Technical audit of frozen clinical D.1 decisions. No generation or benchmark edits."""

import argparse
import hashlib
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import sqlglot
from sqlglot import exp
from healthbench.database import execute
from healthbench.datasets import load as dev_load
from healthbench.evaluation import scorers
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from .d1_tables import STUDY as DEV, read_rows, verify as verify_dev
from .external_d1 import OUT as EXT, sources
from .external_d1_tables import STUDY as PRIOR, verify as verify_ext
from .transfer import load, scorer, validated, answer_hash

PLAN = ROOT / "experiments/2026-12-19-semantic"
OUT = ROOT / "runs/semantic-2026-12-19"
DBS = ("mimic_iv", "eicu", "mimic_iii")
HIT = "correct_sql"
DIFF = "wrong_result"


def check(filename):
    for line in (PLAN / filename).read_text().splitlines():
        h, path = line.split(maxsplit=1)
        if digest(ROOT / path) != h:
            raise ValueError(path)


def features(sql):
    expr = sqlglot.parse_one(sql, read="sqlite")
    projection = (
        expr.expressions[0]
        if isinstance(expr, exp.Select) and len(expr.expressions) == 1
        else None
    )
    kind = "other"
    if projection is not None:
        term = projection.unalias().unnest()
        if isinstance(term, (exp.Predicate, exp.Exists, exp.Not, exp.And, exp.Or)):
            kind = "boolean"
            if (
                isinstance(term, exp.GT)
                and isinstance(term.this, exp.Count)
                and isinstance(term.this.this, exp.Star)
                and term.expression.sql() == "0"
            ):
                kind = "existence"
    temporal = bool(
        re.search(
            r"(?i)\b(?:strftime|date|time|datetime|julianday|unixepoch)\s*\(|\b\d{4}-\d\d-\d\d\b",
            sql,
        )
    )
    return kind, int(temporal)


def shape(rows):
    if not rows:
        return "empty"
    if all(v is None for r in rows for v in r):
        return "null"
    if len(rows) == len(rows[0]) == 1:
        x = rows[0][0]
        if isinstance(x, (int, float)) and x in (0, 1):
            return str(int(x))
        if isinstance(x, str) and x.strip().lower() in (
            "yes",
            "no",
            "true",
            "false",
            "0",
            "1",
        ):
            return "text_boolean"
    return "other"


def read_inputs():
    verify_dev()
    verify_ext()
    _, utils, post = scorers()
    external, _ = load()
    audit = validated(external)
    source = sources(external)
    post_ext, process_ext = scorer()
    folder = ROOT / "runs/baseline-d1"
    cfg = read(DEV / "manifest.json")["runs"]["d1"]
    cases = read(folder / "dataset.json")["cases"]
    if (
        digest(folder / "dataset.json") != cfg["protocol"]["dataset"]
        or read(folder / "config.json") != cfg["protocol"]
    ):
        raise ValueError("D.1 config")
    if (
        hashlib.sha256(
            "".join(
                digest(folder / "predictions" / (k + ".json")) for k in cases
            ).encode()
        ).hexdigest()
        != cfg["predictions"]
    ):
        raise ValueError("D.1 digest")
    hist = [
        r
        for r in read_rows((DEV / "outcomes.csv").read_bytes())
        if r["dataset"] == "ehrsql"
    ]
    iv = dev_load("ehrsql")
    data = []
    for c, row, raw in zip(
        iv,
        [r for r in hist if r["variant"] == "d1"],
        [r for r in hist if r["variant"] == "c3r"],
        strict=True,
    ):
        pred = read(folder / "predictions" / (c.key + ".json"))
        if pred["key"] != c.key:
            raise ValueError(c.key)
        data.append(
            (
                c,
                row["ordinal"],
                row["status"],
                raw["status"],
                pred,
                post.post_process_sql,
                utils.process_answer,
                None,
            )
        )
    for c, a, row in zip(
        external, audit, read_rows((PRIOR / "outcomes.csv").read_bytes()), strict=True
    ):
        pred = read(EXT / "validated" / (c.key + ".json"))
        orig = source[c.key][0]
        if (
            (row["dataset"], row["ordinal"]) != (c.dataset, c.id)
            or pred["response_id"] != orig["response_id"]
            or pred["raw_sql"] != orig.get("sql")
            or (pred["sql"] or "").lower() != (orig["sql"] or "").lower()
        ):
            raise ValueError(c.key)
        data.append(
            (
                c,
                c.id,
                row["d1"],
                row["case_c3"],
                pred,
                post_ext,
                process_ext,
                a.get("result"),
            )
        )
    return data


def run_case(job):
    c, i, status, before, pred, post, process, h = job
    gold = post(c.gold) if c.gold else None
    sql = post(pred["sql"]) if pred.get("sql") else None
    kind, time = features(gold) if gold else ("unsupported", 0)
    result = dict(
        dataset=c.db.stem,
        ordinal=int(i),
        status=status,
        kind=kind,
        temporal=time,
        gold_shape="",
        pred_shape="",
        replay="excluded",
        full="",
        transition="",
        q=c.question,
        gold=gold,
        sql=sql,
        raw=pred.get("raw_sql"),
    )
    if gold is None:
        return result
    if c.dataset == "ehrsql":
        result["transition"] = (
            "gain"
            if before != HIT and status == HIT
            else "loss"
            if before == HIT and status != HIT
            else ""
        )
    else:
        result["transition"] = "gain" if before != HIT and status == HIT else ""
    timeout = 30 if c.dataset == "ehrsql" else 60
    reference = execute(c.db, gold, timeout)
    if (h and answer_hash(process(reference)) != h) or (
        not h and process(reference) != process(c.answer)
    ):
        raise ValueError("Reference drift " + c.key)
    result["gold_shape"] = shape(reference)
    if status not in (HIT, DIFF):
        return result
    try:
        output = execute(c.db, sql, timeout)
    except (sqlite3.Error, OverflowError, ValueError):
        result["replay"] = "failure"
        return result
    match = process(reference) == process(output)
    result.update(
        pred_shape=shape(output),
        replay="stable" if match == (status == HIT) else "drift",
        full=int(sorted(map(str, reference)) == sorted(map(str, output))),
    )
    return result


def main(out):
    check("preflight.sha256")
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    freeze(out / "protocol.json", {"hash": digest(PLAN / "preflight.sha256")})
    folder = out / "cases"
    folder.mkdir(exist_ok=True)
    items = read_inputs()
    print("Input checks passed", len(items), flush=True)
    with ThreadPoolExecutor(10) as pool:
        pending = {}
        for job in items:
            path = folder / f"{job[0].db.stem}-{job[1]}.json"
            if not path.exists():
                pending[pool.submit(run_case, job)] = path
        for i, f in enumerate(as_completed(pending), 1):
            save(pending[f], f.result())
            if i % 500 == 0 or i == len(pending):
                print(i, len(pending), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=OUT)
    main(p.parse_args().out)
