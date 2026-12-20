"""Evaluate all frozen pilot responses locally. Never generate or repair with gold."""

import hashlib
import json
from pathlib import Path

from healthbench import grounding, ollama
from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import sihrd9 as sih
from . import sihrd9_score as scoring
from .qwen_pilot import MODEL, PIN, decode
from .qwen_tables import ARMS, performance, summarize
from .tables import csv_bytes


def inventory(out):
    cfg = read(out / "generation.json")
    if (
        cfg["pilot"] != digest(out / "pilot.json")
        or cfg["digest"] != PIN
        or cfg["model"] != MODEL
        or cfg["options"] != ollama.OPTIONS
    ):
        raise ValueError("Generation mismatch")
    records = {}
    signature = hashlib.sha256()
    folder = out / "predictions"
    if len(list(folder.glob("*.json"))) != 80:
        raise ValueError("Expected 80 pilot responses")
    for i in range(20):
        for arm in ARMS[:-1]:
            path = folder / f"{i}-{arm}.json"
            r = read(path)
            if (
                r["model"] != MODEL
                or r["arm"] != arm
                or r["position"] != i
                or any(r[k] != v for k, v in decode(arm, r).items())
            ):
                raise ValueError("Misaligned or edited response")
            signature.update(digest(path).encode())
            records[i, arm] = r
    freeze(
        out / "receipt.json",
        dict(
            generation=digest(out / "generation.json"),
            responses=signature.hexdigest(),
            scorer=digest(Path(__file__)),
            executor=digest(Path(scoring.__file__)),
            validator=digest(Path(grounding.__file__)),
        ),
    )
    return records


def assess(db, judge, case, target, records, mirror, i):
    cache = {}
    for arm in ARMS:
        shared = arm == "d1"
        r = records[i, "c3" if shared else arm]
        if shared:
            r = grounding.apply(mirror, r)
        key = (r["sql"], r["invalid"])
        if key not in cache:
            cache[key] = scoring.evaluate(db, judge, case, target, *key, series=True)
        result = cache[key]
        usage = r["usage"]
        yield dict(
            position=i,
            level=case["difficulty"],
            arm=arm,
            status=result["status"],
            cm=f"{result['cm']:.12f}",
            grounding=r["grounding"]["status"] if shared else "",
            input="" if shared else usage["prompt_eval_count"],
            output="" if shared else usage["eval_count"],
            decode_s="" if shared else usage["eval_duration"] / 1e9,
            elapsed_s="" if shared else r["elapsed_s"],
        )


def score(out, db_path, source, cases):
    records = inventory(out)
    judge = scoring.evaluator(source)
    reference = json.loads(
        (source / "eval/gold_v32.json").read_text(), object_hook=scoring.decode
    )["cases"]
    rows = []
    folder = out / "scores"
    folder.mkdir(exist_ok=True)
    with sih.connect(db_path) as db:
        scoring.resources(db)
        for i, case in enumerate(cases):
            path = folder / f"{i}.json"
            if not path.exists():
                target = reference[case["id"]]["rows"]
                group = list(
                    assess(db, judge, case, target, records, out / "catalog.sqlite", i)
                )
                freeze(path, group)
            rows.extend(read(path))
            print(i + 1, "of 20 scored", flush=True)
    metrics = summarize(rows)
    for name, table in [
        ("outcomes", rows),
        ("metrics", metrics),
        ("performance", performance(rows)),
    ]:
        (out / f"{name}.csv").write_bytes(csv_bytes(table))
