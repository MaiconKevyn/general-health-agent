"""Private, resumable scoring of the two new generations. No API access."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import fcntl
import os
from pathlib import Path
import time

from healthbench.d1 import configuration
from healthbench.grounding import apply
from healthbench.prepare import digest, ROOT
from healthbench.run import freeze, read, save
from healthbench.score import evaluate
from .external_d1 import identity, normalized
from .semantic import read_inputs
from .transfer import load, validated, scorer
from .transfer_score import gold_index, score
from .variability_generate import BASE, private, verified


def validate_config(folder, rep, stamp, keys):
    cfg = read(folder / "config.json")
    dataset = read(folder / "dataset.json")
    if (
        dataset["preflight"] != stamp
        or dataset["rep"] != rep
        or len(dataset["cases"]) != len(keys)
        or set(dataset["cases"]) != set(keys)
    ):
        raise ValueError("Wrong generation inventory")
    expected = read(BASE / "config.json")
    for name in ("audit", "dataset"):
        expected[name] = digest(folder / f"{name}.json")
    if cfg != expected:
        raise ValueError("Changed C.3 config")
    d1 = read(ROOT / "runs/baseline-d1/config.json")
    d1.update(audit=cfg["audit"], dataset=cfg["dataset"])
    if configuration(cfg) != d1:
        raise ValueError("Changed D.1 config")
    return dataset["cases"]


def variants(case, record, ref, post, process):
    """Score equal effective SQL once within a generation, never across generations."""
    raw, final = record["raw_sql"], record.get("sql")
    checks = record["grounding"]["checks"]
    if case.dataset == "ehrsql":
        before = evaluate(case, dict(record, sql=raw))["status"]
        after = before if raw == final else evaluate(case, record)["status"]
        return dict(c3=before, d1=after, case_c3="", case_d1="", fallback=0)
    cache = {}
    result = dict(fallback=0)
    for name, sql in (("c3", raw), ("d1", final)):
        main, alternate, fallback = normalized(sql, checks, post)
        result["fallback"] |= int(fallback)
        for prefix, effective in (("", main), ("case_", alternate)):
            if effective not in cache:
                cache[effective] = score(
                    case, dict(record, sql=effective), ref, identity, process
                )[0]
            result[prefix + name] = cache[effective]
    return result


def run(out, workers, follow):
    stamp = verified()
    cases = {c.key: c for c, *_ in read_inputs()}
    items, _ = load()
    post, process = scorer()
    folders = [out / f"r{r}" for r in (2, 3)]
    orders = [
        validate_config(folder, r, stamp, cases) for r, folder in enumerate(folders, 2)
    ]
    for folder in folders:
        (folder / "scores").mkdir(exist_ok=True)
    freeze(out / "scoring.json", dict(preflight=stamp, script=digest(Path(__file__))))
    with ThreadPoolExecutor(workers) as pool:
        refs = gold_index(items, validated(items), post, process, pool)
        print("Checked external references", len(refs), flush=True)

        def one(job):
            folder, key = job
            path = folder / "predictions" / (key + ".json")
            target = folder / "scores" / path.name
            signed = digest(path)
            if target.exists():
                if read(target)["source_sha256"] != signed:
                    raise ValueError("Checkpoint drift")
                return
            c = cases[key]
            pred = read(path)
            if (
                pred["key"] != key
                or pred["model"] != "gpt-6-luna"
                or not pred["response_id"]
                or "grounding" in pred
                or "plan" in pred
            ):
                raise ValueError(key)
            record = apply(c.db, pred)
            status = variants(c, record, refs.get(key), post, process)
            save(target, dict(record, source_sha256=signed, statuses=status))

        pending = [
            (folder, k)
            for pair in zip(*orders, strict=True)
            for folder, k in zip(folders, pair, strict=True)
        ]
        deadline = time.monotonic() + follow
        while pending:
            ready = []
            left = []
            for folder, k in pending:
                batch = (
                    ready
                    if (folder / "predictions" / (k + ".json")).is_file()
                    else left
                )
                batch.append((folder, k))
            if ready:
                list(pool.map(one, ready))
                print("Scored", 2 * len(cases) - len(left), flush=True)
            elif time.monotonic() >= deadline:
                raise RuntimeError(
                    f"Pending {len(left)} predictions. Resume after generation."
                )
            else:
                time.sleep(5)
            pending = left


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--workers", type=int, default=4, choices=range(1, 9))
    p.add_argument(
        "--follow", type=int, default=0, help="Seconds to wait for pending predictions"
    )
    a = p.parse_args()
    out = private(a.out)
    with (out / ".score.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(out, a.workers, a.follow)
