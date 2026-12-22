"""Recheck the selected controls and witnesses offline. All detailed files stay private."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
from healthbench.database import execute
from healthbench.prepare import ROOT, digest
from healthbench.run import read
from . import audit_replay as replay
from .audit_tables import original_pairs, rows, witnesses, STUDY, SCENARIOS
from .robust_run import fingerprint, difference
from .robust_prepare import SOURCES, checked
from .semantic import read_inputs
from .persistence_tables import verify_inputs


def select():
    primary = dict(original_pairs())
    extra = {
        (r["dataset"], r["ordinal"], r["arm"]): r
        for r in rows((STUDY / "labels.csv").read_bytes())
    }
    keys = {}
    for (d, i), a in primary.items():
        if not a or (d, i, "r2") not in extra:
            continue
        b, c = (witnesses(extra[d, i, arm]) for arm in ("r2", "r3"))
        if b is None or c is None:
            raise ValueError("Incomplete panel")
        common = a & b & c
        if common:
            keys[d, i] = [s for s in SCENARIOS if s in common]
    return keys, extra


def compare(case, paths, scenes, states):
    d, i, question, queries, process = case
    timeout = 30 if d == "mimic_iv" else 60
    data = {}
    for scene in ["original", *scenes]:
        results = [execute(paths[d, scene], q, timeout) for q in queries]
        ref = results[0]
        for arm, pred in zip(["r1", "r2", "r3"], results[1:], strict=True):
            match = process(ref) == process(pred)
            full = fingerprint(ref) == fingerprint(pred)
            if scene == "original":
                if not (match and full):
                    raise ValueError("Control drift")
            elif match or full or difference(ref, pred) != states[d, i, arm][scene]:
                raise ValueError("Witness drift")
        data[scene] = results
    return dict(dataset=d, ordinal=i, question=question, queries=queries, results=data)


def run(folder, out):
    verify_inputs()
    out = out.resolve()
    if not out.is_relative_to((ROOT / "runs").resolve()):
        raise ValueError("Private output must be under runs")
    folder = checked(folder)
    keys, states = select()
    from .robust_tables import group_cases, STUDY as robust

    cases, pairs = group_cases((robust / "pairs.csv").read_bytes())
    for code, r in cases.items():
        states[r["dataset"], r["ordinal"], "r1"] = {
            s: v["detail"] for s, v in pairs[code].items()
        }
    paths = {}
    jobs = []
    for d, source in SOURCES.items():
        paths[d, "original"] = source
        base = digest(source)
        for s in {s for k, ss in keys.items() if k[0] == d for s in ss}:
            receipt = read(folder / f"{d}-{s}.json")
            paths[d, s] = folder / f"{d}-{s}.sqlite"
            if receipt["source"] != base or digest(paths[d, s]) != receipt["sha256"]:
                raise ValueError("Modified database")
    luna = ROOT / "runs/variability-2026-12-20"
    # Match the complete private prediction inventories to the frozen public studies.
    full = replay.inventory(luna, ROOT / "runs/mini-2026-12-20")
    sql = {
        (d, i): (ref, arms) for d, group in full.items() for i, ref, arms, *_ in group
    }
    for c, i, _, _, pred, post, process, *_ in read_inputs():
        k = (c.db.stem, str(i))
        if k not in keys:
            continue
        ref, arms = sql[k]
        queries = [ref, post(pred["sql"]), arms["r2"], arms["r3"]]
        jobs.append((*k, c.question, queries, process))
    if len(jobs) != 93 or {x[:2] for x in jobs} != keys.keys():
        raise ValueError("Incomplete cohort")
    with ThreadPoolExecutor(5) as pool:
        records = list(
            pool.map(lambda job: compare(job, paths, keys[job[:2]], states), jobs)
        )
    out.mkdir(parents=True, exist_ok=False, mode=0o700)
    with (out / "PRIVATE.json").open("x") as f:
        json.dump(records, f, ensure_ascii=False)
    print(
        len(records),
        "questions,",
        sum(len(r["results"]) - 1 for r in records),
        "common witnesses",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / "runs/audit-rq3-20261222")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    run(args.folder, args.out)
