"""Replay fixed D.1 outputs privately. No generation, scoring changes or raw exports."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import os
from pathlib import Path
import sqlite3
import time

from healthbench.database import execute
from healthbench.prepare import ROOT, digest
from healthbench.run import read, freeze
from . import mini_freeze, variability_freeze
from .robust_prepare import checked, SOURCES
from .robust_run import difference, fingerprint
from .robust_tables import STUDY as ROBUST, SCENARIOS, group_cases
from .semantic import read_inputs
from .semantic_tables import rows
from .tables import csv_bytes, sha
from .transfer import answer_hash
from .variability_tables import HIT, STUDY as RUNS, groups

STUDY = ROOT / "experiments/2026-12-22-audit"
MINI = ROOT / "experiments/2026-12-20-mini"


def inventory(luna, mini):
    for folder, public, collect in (
        (luna, RUNS, variability_freeze.collect),
        (mini, MINI, mini_freeze.collect),
    ):
        data, receipt = collect(folder)
        manifest = read(public / "manifest.json")
        if data != (public / "outcomes.csv").read_bytes() or any(
            manifest[k] != v for k, v in receipt.items()
        ):
            raise ValueError("Private and public records differ")
    cases, _ = group_cases((ROBUST / "pairs.csv").read_bytes())
    eligible = {(r["dataset"], r["ordinal"]) for r in cases.values() if r["eligible"]}
    mini_hits = {
        (r["dataset"], r["ordinal"])
        for r in rows((MINI / "outcomes.csv").read_bytes())
        if r["dataset"] in SOURCES and r["d1"] == HIT
    }
    repeated = {
        (db, q[0]["ordinal"])
        for db, panel in groups((RUNS / "outcomes.csv").read_bytes())
        for q in panel
        if all(r["d1"] == HIT for r in q)
    } & eligible
    jobs = {db: [] for db in SOURCES}
    for c, i, _, _, _, post, process, h in read_inputs():
        db = c.db.stem
        key = db, str(i)
        folders = {}
        if key in repeated:
            folders.update(r2=luna / "r2", r3=luna / "r3")
        if key in mini_hits:
            folders["mini"] = mini
        if not folders:
            continue
        sql = {}
        for arm, folder in folders.items():
            record = read(folder / "scores" / (c.key + ".json"))
            if record["key"] != c.key or record["statuses"]["d1"] != HIT:
                raise ValueError("Unpaired hit")
            sql[arm] = post(record["sql"])
        jobs[db].append((str(i), post(c.gold), sql, process, h, c.answer))
    return jobs


def compare(ref, pred, process):
    return (
        process(ref),
        process(pred),
        fingerprint(ref),
        fingerprint(pred),
        difference(ref, pred),
    )


def evaluate(job, path, seconds, control):
    i, gold, predictions, process, signature, answer = job
    if control is not None:
        predictions = {
            a: s for a, s in predictions.items() if control[i][a] == "eligible"
        }
    output = {}
    if not predictions:
        return i, output
    try:
        ref = execute(path, gold, seconds)
    except (sqlite3.Error, OverflowError, ValueError):
        return i, dict.fromkeys(predictions, "failure")
    if control is None:
        value = process(ref)
        if not (
            answer_hash(value) == signature if signature else value == process(answer)
        ):
            raise RuntimeError("Reference drift")
    for sql in dict.fromkeys(predictions.values()):
        try:
            pred = execute(path, sql, seconds)
            pair = compare(ref, pred, process)
            a, b, x, y, detail = pair
            if control is None:
                state = "drift" if a != b else "eligible" if x == y else "partial"
            elif a == b and x == y:
                state = "same"
            elif pair != compare(
                execute(path, gold, seconds), execute(path, sql, seconds), process
            ):
                state = "unstable"
            elif a == b:
                state = "normalized"
            elif x == y:
                state = "format"
            else:
                state = detail
        except (sqlite3.Error, OverflowError, ValueError):
            state = "failure"
        output.update({a: state for a, s in predictions.items() if s == sql})
    return i, output


def run(out, luna, mini):
    out = checked(out)
    if not (out / "prepared.json").is_file():
        raise ValueError("Run research.robust_prepare first")
    pins = STUDY / "inputs.sha256"
    for line in pins.read_text().splitlines():
        h, name = line.split(maxsplit=1)
        if h != digest(ROOT / name):
            raise ValueError(name)
    jobs = inventory(luna, mini)
    freeze(
        out / "audit.json",
        dict(script=digest(Path(__file__)), inputs=digest(pins), workers=10),
    )
    result = []
    with ThreadPoolExecutor(10) as pool:
        for db, source in SOURCES.items():
            panel = jobs[db]
            original = digest(source)
            records = {}
            for scene in ("original", *SCENARIOS):
                path = source
                if scene != "original":
                    receipt = read(out / f"{db}-{scene}.json")
                    path = out / f"{db}-{scene}.sqlite"
                    if (
                        receipt["source"] != original
                        or digest(path) != receipt["sha256"]
                    ):
                        raise ValueError("Database drift")
                target = out / f"audit-{db}-{scene}.json"
                start = time.monotonic()
                if not target.exists():
                    worker = partial(
                        evaluate,
                        path=path,
                        seconds=30 if db == "mimic_iv" else 60,
                        control=records.get("original"),
                    )
                    freeze(target, dict(pool.map(worker, panel)))
                records[scene] = read(target)
                if set(records[scene]) != {job[0] for job in panel}:
                    raise ValueError("Incomplete scenario")
                print(
                    db,
                    scene,
                    round(time.monotonic() - start, 1),
                    Counter(s for row in records[scene].values() for s in row.values()),
                    flush=True,
                )
            if digest(source) != original:
                raise ValueError("Source changed")
            for i, _, arms, *_ in panel:
                for arm in arms:
                    result.append(
                        dict(
                            dataset=db,
                            ordinal=i,
                            arm=arm,
                            **{s: data[i].get(arm, "") for s, data in records.items()},
                        )
                    )
    data = csv_bytes(result)
    with (out / "labels.csv").open("xb") as f:
        f.write(data)
    print(len(result), sha(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--luna", type=Path, default=ROOT / "runs/variability-2026-12-20"
    )
    parser.add_argument("--mini", type=Path, default=ROOT / "runs/mini-2026-12-20")
    args = parser.parse_args()
    os.umask(0o077)
    run(args.out, args.luna, args.mini)
