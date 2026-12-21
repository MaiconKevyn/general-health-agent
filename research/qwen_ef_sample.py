"""Reproduce the 50-case prefix or its fixed stratified extension to 100."""

import argparse
import fcntl
from hashlib import sha256
from itertools import islice
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import qwen_ef as run, sample100, sample_sets
from .variability_generate import private

N = 50


def prefix(cases):
    return list(islice(run.schedule(cases), N * len(run.ARMS)))


def schedule(cases, size):
    if size == N:
        return prefix(cases)
    if size != 100:
        raise ValueError("Unknown sample size")
    selected = sample100.positions("sihrd9", [c["difficulty"] for c in cases])
    groups = {i: [] for i in selected}
    for i, arm in run.schedule(cases):
        if i in groups:
            groups[i].append((i, arm))
    return [item for i in selected for item in groups[i]]


def snapshot(out, items):
    hashes = {k: sha256() for k in run.ARMS}
    selected = {i for i, _ in items}
    if (
        len(selected) not in (N, 100)
        or len(items) != len(selected) * len(run.ARMS)
        or set(items) != {(i, a) for i in selected for a in run.ARMS}
    ):
        raise ValueError("Incomplete sample")
    for i, arm in items:
        path = run.path_for(out, i, arm)
        run.validate(read(path), i, arm)
        hashes[arm].update(digest(path).encode())
    return {k: h.hexdigest() for k, h in hashes.items()}


def generate(out, items, ddl, data):
    client = None
    for n, (i, arm) in enumerate(items, 1):
        path = run.path_for(out, i, arm)
        if path.exists():
            run.validate(read(path), i, arm)
            continue
        if client is None:
            if run.ollama.request("version")["version"] != run.VERSION:
                raise ValueError("Unexpected Ollama version")
            client = run.ollama.Ollama(run.pilot.MODEL)
        run.pilot.check_model()
        path.parent.mkdir(parents=True, exist_ok=True)
        pred = run.predict(client, ddl, data[arm][i], arm)
        record = dict(**pred, ordinal=i, arm=arm)
        freeze(path, record)
        run.validate(record, i, arm)
        print(
            n,
            arm,
            record["stop"],
            record["elapsed_s"],
            record["usage"]["prompt_eval_count"],
            record["usage"]["eval_count"],
            flush=True,
        )
    if client is not None:
        run.pilot.check_model()
    freeze(out / "sample_responses.json", snapshot(out, items))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "generate", "score"))
    for key in ("out", "base", "source", "db", "e", "f", "f456"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--size", type=int, choices=(50, 100), default=100)
    args = parser.parse_args()
    args.out = private(args.out)
    with (args.out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = run.sih.inputs(args.source)
        if args.size == 100:
            sample_sets.load("sihrd9", args.source)
        ddl, data = run.configure(args, cases)
        freeze(
            args.out / "sample.md.json",
            dict(
                protocol=digest(run.STUDY / "sample.md"),
                extension=digest(run.STUDY / "sample100.md")
                if args.size == 100
                else None,
                selector=digest(Path(sample100.__file__)),
                samples=digest(sample_sets.STUDY / "samples.json"),
                size=args.size,
                runner=digest(Path(__file__)),
            ),
        )
        items = schedule(cases, args.size)
        if args.action == "generate":
            generate(args.out, items, ddl, data)
        if args.action == "score":
            from .qwen_ef_score import score

            if snapshot(args.out, items) != read(args.out / "sample_responses.json"):
                raise ValueError("Changed sample")
            score(args, cases, sample=items)


if __name__ == "__main__":
    main()
