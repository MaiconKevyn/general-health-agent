"""Offline sensitivity explorer. Only aggregated scenario signatures enter HTML."""

import argparse
from collections import Counter
import json
from pathlib import Path

from .robust_tables import STUDY, SCENARIOS, group_cases, verify


def signature(r):
    if r["state"] != "different":
        return {"same": "=", "normalized": "~", "format": "~"}.get(r["state"], "?")
    if r["detail"].startswith("flip"):
        return "F"
    if r["detail"] in {"numeric_close", "empty_null"}:
        return "N"
    if r["detail"] == "ref_absent":
        return "R"
    if r["detail"] == "pred_absent":
        return "P"
    return "D"


def report(study, output):
    verify(study)
    cases, groups = group_cases((study / "pairs.csv").read_bytes())
    stats = Counter(
        (r["dataset"], "".join(signature(groups[k][s]) for s in SCENARIOS))
        for k, r in cases.items()
        if r["eligible"]
    )
    template = Path(__file__).with_name("robust_view.html").read_text()
    data = json.dumps([[db, code, n] for (db, code), n in sorted(stats.items())])
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open("x") as f:
        f.write(template.replace("__SIGNATURES__", data))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, default=STUDY)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    report(a.study, a.out)
