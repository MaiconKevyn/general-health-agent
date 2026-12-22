"""Offline diagnostic. Never route alternative scores back into generation."""

import argparse
from contextlib import nullcontext
from collections import Counter
import os
from pathlib import Path

from sqlglot import exp
from healthbench import h14, grounding, h11
from healthbench.run import freeze, read
from healthbench.prepare import digest
from . import h20_sample, h20_tables as prior, sihrd9_score
from .ablation_runner import evaluate, protocol, store
from .discovery_score import connection
from .tables import csv_bytes

STUDY = prior.STUDY.parent / "h20-audit"


def substitute(job, option):
    table, field = option["alternative"].split(".")
    if table != option["current"].split(".")[0] or not option["spans"]:
        raise ValueError("Unexpected substitution")
    dialect = job["dialect"]
    replacement = exp.to_identifier(field, quoted=True).sql(dialect=dialect.lower())
    sql = job["draft"]
    boundary = len(sql)
    for start, end in reversed(option["spans"]):
        if not 0 <= start < end <= boundary:
            raise ValueError("Bad span")
        sql = sql[:start] + replacement + sql[end:]
        boundary = start
    if sql == job["draft"] or h11.query(sql, dialect) is None:
        raise ValueError("Invalid edit")
    return sql


def restore(params, job):
    question, dialect, sql, facts, graph = params
    context = dict(
        question=question, dialect=dialect, draft=sql, entries={}, evidence={}
    )
    restored = h14.prepare_job(context, facts, graph)
    choices = restored.pop("choices")
    checks = list(zip(choices, job["tests"], strict=True))
    accepted = [
        dict(c, current_support=t) for c, t in checks if t in ("weak", "supported")
    ]
    if dict(restored, choices=accepted, tests=job["tests"]) != job:
        raise ValueError("H.20 inputs or order changed")
    return checks


def run(args):
    prior.verify()
    args.model = "gpt-6-luna"
    cfg, cohort = h20_sample.inputs(args)
    rec = read(prior.STUDY / "receipts.json")
    args.out.mkdir(exist_ok=True, parents=True)
    freeze(
        args.out / "config.json",
        dict(
            runner=digest(Path(__file__)),
            protocol=digest(STUDY / "protocol.md"),
            parent=digest(prior.STUDY / "receipts.json"),
            environment=cfg["runtime"],
        ),
    )
    sources = {(r["dataset"], int(r["pair"])): r for r in prior.base()}
    inventory = []
    trials = []
    with store.journal(args.run) as log:
        if cfg != log.config or log.identity != rec["journal"]:
            raise ValueError("Journal mismatch")
        for step, expected in rec["seals"].items():
            log.check_seal(step)
            if log.get("seal", step)["digest"] != expected:
                raise ValueError("Changed seal")
        for name, order in cfg["sample_order"].items():
            refs = evaluate.references(name, args)
            duck = name == "sihrd9"
            judge = sihrd9_score.evaluator(args.source) if duck else None
            with connection(args.db, args.out) if duck else nullcontext() as db:
                if duck:
                    sihrd9_score.resources(db)
                for pair, i in enumerate(order, 1):
                    key = protocol.case_key(name, i, "h20")
                    job = log.get("stage", key, log.identity)["job"]
                    mirror, params = cohort[name, i]
                    checks = restore(params, job)
                    row = sources[name, pair]
                    if not int(row["answerable"]):
                        continue
                    case, ref = refs[i]
                    path = args.h14 / name / f"h14-{pair - 1}.json"
                    if (
                        digest(path)
                        != read(args.h14 / "h14.json")[str(path.relative_to(args.h14))]
                    ):
                        raise ValueError("Changed full H.14")
                    full = grounding.apply(mirror, read(path))["sql"]
                    gold = case["gold_sql"] if duck else case.gold
                    draft = job["draft"]
                    private = args.out / f"{name}-{pair}.json"
                    freeze(
                        private,
                        dict(
                            draft=draft,
                            gold=gold,
                            question=job["question"],
                            full=full,
                            checks=checks,
                        ),
                    )
                    inventory.append(
                        dict(
                            dataset=name,
                            pair=pair,
                            trigger=job["trigger"],
                            same=int(draft == full),
                        )
                    )
                    for num, (option, test) in enumerate(checks, 1):
                        sql = substitute(job, option)
                        cue = prior.distinctive_cue(dict(job, choices=[option]))
                        dest = args.out / f"{name}-{pair}-{num}.json"
                        if not dest.exists():
                            result = evaluate.assess(
                                case, ref, dict(sql=sql, invalid=False), db, judge
                            )
                            freeze(dest, dict(sql=sql, status=result["status"]))
                        saved = read(dest)
                        if sql != saved["sql"]:
                            raise ValueError("Changed candidate")
                        trials.append(
                            dict(
                                dataset=name,
                                pair=pair,
                                option=num,
                                test=test,
                                cue=int(cue),
                                status=saved["status"],
                            )
                        )
            print(
                name,
                len(inventory),
                len(trials),
                Counter(t["status"] for t in trials),
                flush=True,
            )
    if len(inventory) != 514:
        raise ValueError("Coverage drift")
    for file, rows in (("routes", inventory), ("trials", trials)):
        (args.out / (file + ".csv")).write_bytes(csv_bytes(rows))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    for name in (
        "base",
        "h10",
        "h14",
        "source",
        "db",
        "inventory",
        "previous",
        "out",
        "run",
    ):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
