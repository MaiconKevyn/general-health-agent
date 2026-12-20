"""Local paired Qwen experiment on all SIHRD9 questions. No external inference."""

import argparse
import fcntl
import hashlib
import json
from pathlib import Path

from healthbench import agent, combined, grounding, ollama
from healthbench.linking.context import ContextBuilder
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read, save
from . import qwen_pilot as pilot
from . import sihrd9 as sih
from . import sihrd9_score as scoring
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-20-qwen400"
ARMS = ("zero", "c3")


def schedule(cases):
    levels = [
        [i for i, c in enumerate(cases) if c["difficulty"] == k] for k in sih.LEVELS
    ]
    return [i for group in zip(*levels, strict=True) for i in group]


def order(i):
    return ARMS if (i // 4) % 2 == 0 else ARMS[::-1]


def prepare(out, db, cases):
    audit = (out / "audit.log").read_text()
    if (
        "Resultados conferidos com gold_v32.json." not in audit
        or "400 referências executadas." not in audit
    ):
        raise ValueError("Run the full SIHRD9 reference audit first")
    info = pilot.db_receipt(db)
    if digest(db) != info["sha256"] or info != pilot.db_receipt(db):
        raise ValueError("Database mismatch")
    mirror = out / "catalog.sqlite"
    if mirror.exists():
        raise FileExistsError(mirror)
    with sih.connect(db) as conn:
        ddl = sih.catalog(conn, mirror)
    builder = ContextBuilder.from_database(mirror)
    jobs = []
    for case in cases:
        q = case["question"]
        jobs.append(dict(question=q, evidence=builder.build(q)))
    freeze(out / "jobs.json", dict(ddl=ddl, jobs=jobs))
    freeze(
        out / "inputs.json",
        dict(
            db=info,
            files={
                k: digest(out / k) for k in ("audit.log", "jobs.json", "catalog.sqlite")
            },
        ),
    )
    print(
        len(jobs),
        "questions,",
        sum(bool(j["evidence"]) for j in jobs),
        "with candidates",
    )


def config(out, db):
    meta = read(out / "inputs.json")
    if meta["db"] != pilot.db_receipt(db) or any(
        digest(out / k) != v for k, v in meta["files"].items()
    ):
        raise ValueError("Changed prepared inputs")
    return dict(
        model=pilot.MODEL,
        digest=pilot.PIN,
        options=ollama.OPTIONS,
        inputs=digest(out / "inputs.json"),
        protocol=digest(STUDY / "protocol.md"),
        sources={
            p.name: digest(p)
            for p in (
                Path(__file__),
                Path(pilot.__file__),
                Path(ollama.__file__),
                Path(sih.__file__),
                Path(agent.__file__),
                Path(combined.__file__),
                Path(grounding.__file__),
                Path(scoring.__file__),
                ROOT / "healthbench/output.py",
                ROOT / "healthbench/projection.py",
                ROOT / "healthbench/ranking.py",
            )
        },
    )


def generate(out, settings, cases):
    pilot.check_model()
    client = ollama.Ollama(pilot.MODEL)
    version = ollama.request("version")["version"]
    if version != "0.40.24":
        raise ValueError("Unexpected Ollama version")
    freeze(out / "generation.json", dict(**settings, version=version))
    folder = out / "predictions"
    folder.mkdir(exist_ok=True)
    data = read(out / "jobs.json")
    for step, i in enumerate(schedule(cases)):
        job = data["jobs"][i]
        if job["question"] != cases[i]["question"]:
            raise ValueError("Question alignment")
        for arm in order(step):
            path = folder / f"{i}-{arm}.json"
            if path.exists():
                continue
            pilot.check_model()
            messages = pilot.prompt(arm, data["ddl"], **job)
            schema = None if arm == "zero" else agent.FORMAT["json_schema"]["schema"]
            record = client.complete(messages, schema)
            save(path, dict(**record, **pilot.decode(arm, record), arm=arm, position=i))
            print(
                step + 1,
                arm,
                record["usage"]["eval_count"],
                record["elapsed_s"],
                record["finish_reason"],
                flush=True,
            )
    pilot.check_model()


def inventory(out, settings, cases):
    if read(out / "generation.json") != dict(**settings, version="0.40.24"):
        raise ValueError("Generation configuration mismatch")
    folder = out / "predictions"
    if len(list(folder.glob("*.json"))) != 2 * len(cases):
        raise ValueError("Incomplete predictions")
    signature = hashlib.sha256()
    records = {}
    for i in range(len(cases)):
        for arm in ARMS:
            path = folder / f"{i}-{arm}.json"
            r = read(path)
            if (
                r["model"] != pilot.MODEL
                or r["position"] != i
                or r["arm"] != arm
                or any(r[k] != v for k, v in pilot.decode(arm, r).items())
            ):
                raise ValueError("Misaligned response")
            records[i, arm] = r
            signature.update(digest(path).encode())
    freeze(
        out / "receipt.json",
        dict(
            generation=digest(out / "generation.json"), responses=signature.hexdigest()
        ),
    )
    return records


def assess(db, judge, case, target, records, mirror, i):
    cache = {}
    rows = []
    for arm in (*ARMS, "d1"):
        shared = arm == "d1"
        r = records[i, "c3" if shared else arm]
        if shared:
            r = grounding.apply(mirror, r)
        key = (r["sql"], r["invalid"])
        if key not in cache:
            cache[key] = scoring.evaluate(db, judge, case, target, *key, series=True)
        score = cache[key]
        usage = r["usage"]
        rows.append(
            dict(
                position=i,
                level=case["difficulty"],
                arm=arm,
                status=score["status"],
                cm=f"{score['cm']:.12f}",
                grounding=r["grounding"]["status"] if shared else "",
                fence=int(r.get("fence", False)) if arm == "zero" else "",
                finish="" if shared else r["finish_reason"],
                input="" if shared else usage["prompt_eval_count"],
                output="" if shared else usage["eval_count"],
                decode_s="" if shared else usage["eval_duration"] / 1e9,
                elapsed_s="" if shared else r["elapsed_s"],
            )
        )
    return rows


def score(out, db_path, source, cases, settings):
    records = inventory(out, settings, cases)
    judge = scoring.evaluator(source)
    gold = json.loads(
        (source / "eval/gold_v32.json").read_text(), object_hook=scoring.decode
    )["cases"]
    folder = out / "scores"
    folder.mkdir(exist_ok=True)
    with sih.connect(db_path) as db:
        scoring.resources(db)
        for step, i in enumerate(schedule(cases)):
            path = folder / f"{i}.json"
            if path.exists():
                continue
            case = cases[i]
            target = gold[case["id"]]["rows"]
            rows = assess(db, judge, case, target, records, out / "catalog.sqlite", i)
            freeze(path, rows)
            print(step + 1, "of", len(cases), "scored", flush=True)
    from .qwen400_tables import publish

    publish(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for k in ("out", "source", "db"):
        parser.add_argument("--" + k, type=Path, required=True)
    args = parser.parse_args()
    out = private(args.out)
    with (out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = sih.inputs(args.source)
        if args.action == "prepare":
            prepare(out, args.db, cases)
        elif args.action == "generate":
            generate(out, config(out, args.db), cases)
        else:
            score(out, args.db, args.source, cases, config(out, args.db))


if __name__ == "__main__":
    main()
