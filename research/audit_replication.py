"""Offline planning only. Use historical token counts and model rates, never a client."""

from decimal import Decimal
import json
import random

from .semantic_tables import DBS, rows
from .tables import ROOT, csv_bytes, sha
from .variability_tables import groups, STUDY as RUNS

MINI = ROOT / "experiments/2026-12-20-mini"
MODEL = "gpt-5.4-mini-2026-03-17"


def project(panel, usage):
    n = len(panel)
    if len(usage) != n:
        raise ValueError("Incomplete Mini generation")
    for q, r in zip(panel, usage, strict=True):
        if any(q[0][k] != r[k] for k in ("dataset", "ordinal", "answerable")):
            raise ValueError("Mini and Luna must align")
    tokens, cached, output = [
        2 * sum(int(r[field]) for r in usage) for field in ("input", "cached", "output")
    ]
    if not 0 <= cached <= tokens or output < 0:
        raise ValueError("Invalid token counts")
    # Prices recorded in the original study, in USD per million tokens.
    cold = (tokens * Decimal("0.75") + output * Decimal("4.5")) / 1_000_000
    warm = cold - cached * Decimal("0.675") / 1_000_000
    if warm != 2 * sum(Decimal(r["usd"]) for r in usage):
        raise ValueError("Historical token costs changed")
    return dict(
        calls=2 * n,
        input=tokens,
        cached=cached,
        output=output,
        historical_cache_usd=f"{warm:.9f}",
        no_cache_usd=f"{cold:.9f}",
    )


def plan():
    manifest = json.loads((MINI / "manifest.json").read_bytes())
    data = (MINI / "outcomes.csv").read_bytes()
    if manifest["model"] != MODEL or manifest["outcomes"] != sha(data):
        raise ValueError("Changed Mini reference arm")
    usage = rows(data)
    return csv_bytes(
        [
            dict(dataset=db, **project(panel, [r for r in usage if r["dataset"] == db]))
            for db, panel in groups((RUNS / "outcomes.csv").read_bytes())
        ]
    )


def preflight(folder):
    """Rebuild R1 from private artifacts, then derive two orders without exporting IDs."""
    from .mini_freeze import collect
    from .semantic import read_inputs
    from .mini_generate import inventory

    data, receipt = collect(folder)
    if (
        receipt != json.loads((MINI / "manifest.json").read_bytes())
        or data != (MINI / "outcomes.csv").read_bytes()
    ):
        raise ValueError("Private Mini outputs differ")
    cases, _ = inventory()
    keys = [
        c.key for c in cases if c.db.stem in DBS and c.dataset not in {"spider", "bird"}
    ]
    aligned = [c.key for c, *_ in read_inputs()]
    if keys != aligned or len(set(keys)) != 4741:
        raise ValueError("Clinical case list differs")
    for rep in (2, 3):
        order = list(range(len(keys)))
        random.Random(20261222 + rep).shuffle(order)
        print(
            f"R{rep}",
            len(order),
            sha(json.dumps(order, separators=(",", ":")).encode()),
        )


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    from .audit_tables import verify_inputs

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-local", type=Path)
    args = parser.parse_args()
    verify_inputs()
    print(plan().decode(), end="")
    if args.check_local:
        preflight(args.check_local)
