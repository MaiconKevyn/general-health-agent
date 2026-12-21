"""Score locked G.1 decisions without any access to generation."""

import json
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import g1_repair, g1_tables, qwen400, sihrd9 as sih, sihrd9_score as scoring


def assess(db, judge, case, target, d, first, revision):
    cache = {}
    row = dict(
        position=d["position"],
        level=case["difficulty"],
        initial_check=d["initial_check"]["status"],
        final_check=d["final_check"]["status"],
        revised=int(d["revised"]),
        review_s=d["elapsed_s"],
    )
    for arm, sql, invalid in (
        ("d1", d["initial_sql"], first["invalid"]),
        ("g1", d["sql"], d["invalid"]),
    ):
        key = sql, invalid
        if key not in cache:
            cache[key] = scoring.evaluate(
                db, judge, case, target, sql, invalid, series=True
            )
        r = cache[key]
        row[arm] = r["status"]
        row[arm + "_cm"] = f"{r['cm']:.12f}"
    for stage, record in (("initial", first), ("repair", revision)):
        for key, field in (("input", "prompt_eval_count"), ("output", "eval_count")):
            row[f"{stage}_{key}"] = record["usage"][field] if record else ""
        row[stage + "_s"] = record["elapsed_s"] if record else ""
    return row


def score(out, db_path, source, cases):
    if read(out / "final_hashes.json") != g1_repair.snapshot(out, cases):
        raise ValueError("Changed decisions or revisions")
    freeze(
        out / "receipt.json",
        {
            p.name: digest(p)
            for p in (
                out / "initial.json",
                out / "first_hashes.json",
                out / "repair.json",
                out / "final_hashes.json",
                Path(__file__),
                Path(scoring.__file__),
            )
        },
    )
    judge = scoring.evaluator(source)
    gold = json.loads(
        (source / "eval/gold_v32.json").read_text(), object_hook=scoring.decode
    )["cases"]
    scores = out / "scores"
    scores.mkdir(exist_ok=True)
    with sih.connect(db_path) as db:
        scoring.resources(db)
        for step, i in enumerate(qwen400.schedule(cases), 1):
            name = f"{i}.json"
            if (scores / name).exists():
                continue
            d = read(out / "decisions" / name)
            first = read(out / "initial" / name)
            first.update(qwen400.pilot.decode("c3", first))
            revision = read(out / "revisions" / name) if d["revised"] else None
            case = cases[i]
            row = assess(db, judge, case, gold[case["id"]]["rows"], d, first, revision)
            freeze(scores / name, row)
            print(step, "of", len(cases), "scored", flush=True)
    rows = [read(scores / f"{i}.json") for i in range(len(cases))]
    g1_tables.publish(out, rows)
