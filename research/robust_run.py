"""Read-only paired execution on the original and every prepared counterfactual."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from hashlib import sha256
from pathlib import Path
import sqlite3
import time

from healthbench.database import execute
from healthbench.evaluation import scorers
from healthbench.prepare import digest, ROOT
from healthbench.run import freeze, read, save
from .robust_prepare import checked, PLAN, SOURCES
from .robust_instances import SCENARIOS
from .semantic import shape
from .transfer import scorer, answer_hash


def fingerprint(rows):
    return sha256(repr(sorted(map(str, rows))).encode()).hexdigest()


def difference(a, b):
    x, y = shape(a), shape(b)
    if {x, y} == {"0", "1"}:
        return f"flip_{x}_{y}"
    missing = {"null", "empty"}
    if {x, y} == missing:
        return "empty_null"
    if x in missing or y in missing:
        if x in missing and y in missing:
            return "null_count"
        return "ref_absent" if x in missing else "pred_absent"
    if len(a) == len(b) == 1 and len(a[0]) == len(b[0]) == 1:
        if (
            all(isinstance(v, (float, int)) for v in (a[0][0], b[0][0]))
            and abs(a[0][0] - b[0][0]) <= 1e-6
        ):
            return "numeric_close"
    return "other"


def evaluate(row, path, process, seconds, baseline):
    case = row["case"]

    def pair():
        a, b = [execute(path, row[k], seconds) for k in ("gold", "sql")]
        return (
            process(a),
            process(b),
            fingerprint(a),
            fingerprint(b),
            difference(a, b),
            shape(a),
            shape(b),
        )

    try:
        values = pair()
        ref, pred, left, right, kind, x, y = values
        raw = left == right
        match = ref == pred
        if baseline is None:
            valid = (
                answer_hash(ref) == row["answer_hash"]
                if row["answer_hash"]
                else ref == process(row["answer"])
            )
            if not valid:
                raise RuntimeError("Original reference mismatch " + case)
            return dict(
                state="stable" if match and raw == bool(row["full"]) else "drift",
                left=left,
                right=right,
                full=int(raw),
            )
        before = baseline[case]
        observed = dict(
            changed_ref=int(before.get("left") != left),
            changed_pred=int(before.get("right") != right),
            gold_shape=x,
            pred_shape=y,
        )
        if match and raw:
            state = "same"
        elif values != pair():
            state = "unstable"
        elif match:
            state = "normalized"
        elif raw:
            state = "format"
        else:
            state = "different"
        return dict(
            state=state, detail=kind if state == "different" else "", **observed
        )
    except (sqlite3.Error, OverflowError, ValueError) as exc:
        return dict(state="failure", error=type(exc).__name__)


def run(out, workers):
    out = checked(out)
    checksum = PLAN / "execution.sha256"
    for line in checksum.read_text().splitlines():
        h, file = line.split(maxsplit=1)
        if digest(ROOT / file) != h:
            raise ValueError(file)
    freeze(out / "execution.json", dict(workers=workers, hash=digest(checksum)))
    cache = read(out / "prepared.json")
    processors = scorers()[1].process_answer, scorer()[1]
    with ThreadPoolExecutor(workers) as pool:
        for d, source in SOURCES.items():
            src_hash = digest(source)
            if cache[d] != digest(out / f"{d}.json"):
                raise ValueError("Changed inputs")
            rows = read(out / f"{d}.json")
            base = None
            for scene in ("original", *SCENARIOS):
                tick = time.monotonic()
                path = source
                if scene != "original":
                    receipt = read(out / f"{d}-{scene}.json")
                    path = out / f"{d}-{scene}.sqlite"
                    if (
                        digest(path) != receipt["sha256"]
                        or src_hash != receipt["source"]
                    ):
                        raise ValueError("Changed database")
                target = out / f"result-{d}-{scene}.json"
                if target.exists():
                    results = read(target)
                else:
                    job = partial(
                        evaluate,
                        path=path,
                        process=processors[int(d != "mimic_iv")],
                        seconds=30 if d == "mimic_iv" else 60,
                        baseline=base,
                    )
                    results = dict(
                        zip((r["case"] for r in rows), pool.map(job, rows), strict=True)
                    )
                    save(target, results)
                if set(results) != {r["case"] for r in rows}:
                    raise ValueError("Incomplete scenario")
                if scene == "original":
                    base = results
                print(
                    d,
                    scene,
                    round(time.monotonic() - tick, 1),
                    Counter(r["state"] for r in results.values()),
                    flush=True,
                )
            if digest(source) != src_hash:
                raise ValueError("Changed original")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=10)
    args = p.parse_args()
    run(args.out, args.workers)
