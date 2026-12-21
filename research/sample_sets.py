"""Materialize only private, versioned development samples. Never call a model."""

import argparse
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

from healthbench import datasets
from healthbench.prepare import RAW, ROOT, SPIDER, check_repos, digest
from healthbench.run import freeze, read
from . import sample100, sihrd9, transfer
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-21-samples"


def stamp(values):
    return sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def spider_levels():
    check_repos()
    suite = RAW / "suite"
    spec = importlib.util.spec_from_file_location(
        "spider_evaluation", suite / "evaluation.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(suite))
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.path[0]
    evaluator = module.Evaluator()
    return [evaluator.eval_hardness(r["sql"]) for r in read(SPIDER / "dev.json")]


def population(name, source=None):
    if name == "sihrd9":
        rows = sihrd9.inputs(source)
        return rows, [r["difficulty"] for r in rows]
    if name in datasets.SIZES:
        rows = datasets.load(name)
    elif name in transfer.SIZES:
        path = f"dataset/ehrsql/{name}/test.json"
        if digest(transfer.DATA / path) != transfer.HASH[path]:
            raise ValueError("Changed transfer population")
        rows = [c for c in transfer.load()[0] if c.dataset == name]
    else:
        raise ValueError(name)
    if name == "spider":
        return rows, spider_levels()
    if name == "bird":
        return rows, [c.difficulty for c in rows]
    return rows, ["answerable" if c.gold is not None else "unanswerable" for c in rows]


def select(name, rows, labels):
    indices = sample100.positions(name, labels)
    selected = [rows[i] for i in indices]
    if name == "sihrd9":
        keys = [r["id"] for r in rows]
        payload = [(r["id"], r["question"], r["gold_sql"]) for r in rows]
    else:
        keys = [c.key for c in rows]
        payload = [
            (c.key, c.db.name, c.question, c.gold, c.reference_time, c.answer)
            for c in rows
        ]
    if len(rows) != len(labels) or len(set(keys)) != len(rows):
        raise ValueError("Misaligned population")
    record = dict(
        seed=sample100.SEED,
        population=len(rows),
        strata=sample100.QUOTAS[name],
        source_sha256=stamp([labels, payload]),
        sample_sha256=stamp(indices),
    )
    return selected, indices, record


def load(name, source=None):
    selected, indices, receipt = select(name, *population(name, source))
    if receipt != read(STUDY / "samples.json")[name]:
        raise ValueError(f"Changed sample for {name}")
    return selected, indices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    folder = private(args.out)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in sample100.QUOTAS:
        rows, indices = load(name, args.source)
        keys = [r["id"] if name == "sihrd9" else r.key for r in rows]
        freeze(folder / f"{name}.json", dict(positions=indices, keys=keys))
        print(name, len(rows), sample100.QUOTAS[name])


if __name__ == "__main__":
    main()
