"""Two new independent calls per clinical question, with disjoint checkpoints."""

import argparse
import fcntl
import os
import random
from pathlib import Path

from dotenv import dotenv_values

from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, generate, read
from .semantic import read_inputs

PLAN = ROOT / "experiments/2026-12-20-variability"
BASE = ROOT / "runs/baseline-d1-raw"
EXTERNAL = ROOT / "runs/transfer-2026-12-19/c3"


def verified():
    pins = PLAN / "preflight.sha256"
    for line in pins.read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if digest(ROOT / name) != expected:
            raise ValueError(name)
    return digest(pins)


def private(out):
    if (ROOT / "runs").resolve() not in out.resolve().parents:
        raise ValueError("Use a new subdirectory of runs/")
    return out.resolve()


def run(out, rep, workers):
    stamp = verified()
    items = [t[0] for t in read_inputs()]
    rows = {
        r["key"]: r
        for source in (BASE, EXTERNAL)
        for r in read(source / "audit.json")
        if r["key"].startswith(("ehrsql-", "eicu-", "mimic_iii-"))
    }
    if len(rows) != 4741 or {c.key for c in items} != rows.keys():
        raise ValueError("Clinical inventory")
    random.Random(20261220 + rep).shuffle(items)
    audit = [rows[c.key] for c in items]
    for c, r in zip(items, audit, strict=True):
        if (
            r.get("error")
            or r.get("mismatch")
            or r["answerable"] != (c.gold is not None)
        ):
            raise ValueError(c.key)
    folder = private(out) / f"r{rep}"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        freeze(
            folder / "dataset.json",
            dict(rep=rep, preflight=stamp, cases=[c.key for c in items]),
        )
        freeze(folder / "audit.json", audit)
        key = ({**dotenv_values(ROOT / ".env"), **os.environ})["OPENAI_API_KEY"]
        generate(folder, items, "gpt-6-luna", key, workers, False, "c3")


if __name__ == "__main__":
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--rep", type=int, choices=[2, 3], required=True)
    p.add_argument("--workers", type=int, default=48, choices=range(1, 49))
    a = p.parse_args()
    run(a.out, a.rep, a.workers)
