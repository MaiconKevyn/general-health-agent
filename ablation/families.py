"""Use published family identifiers at original source positions, never sample ranks."""

import csv
from functools import cache
from io import StringIO
import subprocess

from . import report

FROZEN = "772cfd42d628d638316c1850e85b6103f95223e6"
FAMILIES = dict(
    ehrsql=("mimic_iv", "experiments/2026-12-19-d1/trace.csv"),
    eicu=("eicu", "experiments/2026-12-19-transfer/outcomes.csv"),
    mimic_iii=("mimic_iii", "experiments/2026-12-19-transfer/outcomes.csv"),
)


@cache
def families(name):
    """Published question families by zero-based position."""
    if name not in FAMILIES:
        return {}
    label, path = FAMILIES[name]
    text = subprocess.check_output(
        ["git", "show", f"{FROZEN}:{path}"], cwd=report.ROOT, text=True
    )
    return {
        int(r["ordinal"]) - 1: r["family"]
        for r in csv.DictReader(StringIO(text))
        if r["dataset"] in (name, label) and r["family"] not in ("", "0")
    }


def family_for(dataset, position, answerable):
    family = families(dataset).get(position, "")
    if answerable and dataset in FAMILIES and not family:
        raise ValueError(f"Missing question family: {dataset} {position}")
    return family
