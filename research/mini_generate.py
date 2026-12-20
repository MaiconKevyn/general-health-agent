"""One new C.3 response per case. Only the generate action uses the API."""

import argparse
import fcntl
import os
import random
from pathlib import Path

from dotenv import dotenv_values

from healthbench.d1 import configuration
from healthbench.datasets import SIZES, load
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, generate, read, validate
from . import transfer
from .variability_generate import BASE, private, verified

STUDY = ROOT / "experiments/2026-12-20-mini"
MODEL = "gpt-5.4-mini-2026-03-17"


def inventory():
    verified()
    pins = STUDY / "preflight.sha256"
    for line in pins.read_text().splitlines():
        expected, path = line.split(maxsplit=1)
        if digest(ROOT / path) != expected:
            raise ValueError(path)
    dev = [c for d in SIZES for c in load(d)]
    validate(BASE, dev)
    ext, _ = transfer.load()
    rows = read(BASE / "audit.json") + transfer.validated(ext)
    cases = dev + ext
    if len({c.key for c in cases}) != 6275 or len(cases) != 6275:
        raise ValueError("Incomplete inventory")
    for case, row in zip(cases, rows, strict=True):
        if case.key != row["key"] or row["answerable"] != (case.gold is not None):
            raise ValueError("Bad alignment")
    return cases, rows


def setup(out):
    cases, rows = inventory()
    order = list(range(len(cases)))
    random.Random(20261221).shuffle(order)
    items = [cases[i] for i in order]
    freeze(out / "audit.json", [rows[i] for i in order])
    freeze(
        out / "dataset.json",
        dict(
            cases=[c.key for c in items], preflight=digest(STUDY / "preflight.sha256")
        ),
    )
    cfg = read(BASE / "config.json")
    cfg.update(
        model=MODEL,
        dataset=digest(out / "dataset.json"),
        audit=digest(out / "audit.json"),
    )
    baseline = read(ROOT / "runs/baseline-d1/config.json")
    baseline.update({k: cfg[k] for k in ("model", "dataset", "audit")})
    if configuration(cfg) != baseline:
        raise ValueError("D.1 drift")
    freeze(out / "config.json", cfg)
    return items


def usage(pred):
    if (
        pred["model"] != MODEL
        or pred["tier"] not in ("default", "standard")
        or not pred["response_id"]
    ):
        raise ValueError("Unexpected model, tier or response")
    u = pred["usage"]
    i, o, c = (
        u["prompt_tokens"],
        u["completion_tokens"],
        u["prompt_tokens_details"]["cached_tokens"],
    )
    if min(i - c, c, o) < 0:
        raise ValueError("Invalid usage")
    return dict(
        input=i, output=o, cached=c, usd=((i - c) * 0.75 + c * 0.075 + o * 4.5) / 1e6
    )


def report(out):
    total = 0
    ids = set()
    for f in (out / "predictions").glob("*.json"):
        p = read(f)
        if p["key"] != f.stem or p["response_id"] in ids:
            raise ValueError("Bad checkpoint")
        ids.add(p["response_id"])
        total += usage(p)["usd"]
    print(
        len(ids),
        "calls, USD",
        round(total, 4),
        "projected",
        round(total * 6275 / max(len(ids), 1), 2),
        flush=True,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=["audit", "generate", "usage"])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--limit", type=int, choices=[100, 6275], default=100)
    ap.add_argument("--workers", type=int, default=32)
    args = ap.parse_args()
    os.umask(0o077)
    out = private(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if args.action == "usage":
        report(out)
    else:
        with (out / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            items = setup(out)
            if args.action == "generate":
                key = ({**dotenv_values(ROOT / ".env"), **os.environ})["OPENAI_API_KEY"]
                generate(
                    out, items[: args.limit], MODEL, key, args.workers, False, "c3"
                )
                report(out)
