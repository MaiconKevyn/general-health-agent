"""Reconstruct paired external D.1 tables from non-textual case records."""

from collections import Counter
from decimal import Decimal
import argparse
import json
import math
from pathlib import Path
from statistics import median

from .d1_tables import read_rows
from .tables import ROOT, STATUSES, csv_bytes, paired, sha
from .transfer_tables import STUDY as SOURCE, SPLITS, metrics, cluster_ci

STUDY = ROOT / "experiments/2026-12-19-d1-transfer"
CONDITIONS = ("c3", "d1", "nocase")
MODES = {"published": "", "preserve": "case_"}


def baseline():
    data = (SOURCE / "outcomes.csv").read_bytes()
    if (
        sha(data)
        != json.loads((SOURCE / "manifest.json").read_text())["files"]["outcomes.csv"]
    ):
        raise ValueError("Changed C.3 outcomes")
    return [r for r in read_rows(data) if r["variant"] == "c3"]


def aligned(source, obs):
    if (
        any(source[k] != obs[k] for k in ("dataset", "ordinal"))
        or source["status"] != obs["c3"]
        or source["full_match"] != obs["c3_full"]
        or obs["c3_id"] != "0"
    ):
        raise ValueError("Unpaired C.3")
    states = {}
    for prefix in MODES.values():
        for variant in CONDITIONS:
            v = prefix + variant
            status, full = obs[v], obs[v + "_full"]
            if status not in STATUSES or full not in ("0", "1"):
                raise ValueError("Invalid decision")
            if (
                status in ("missed", "correct_abstention", "invalid")
                or source["status"] in ("missed", "correct_abstention", "invalid")
            ) and status != source["status"]:
                raise ValueError("Changed abstention")
            if (status == "correct_sql" or full == "1") and source["answerable"] != "1":
                raise ValueError("Unanswerable hit")
            if states.setdefault(obs[v + "_id"], (status, full)) != (status, full):
                raise ValueError("Outcome drift on identical SQL")
    if (not int(obs["checks"]) and len(states) != 1) or (
        not int(obs["replaced"])
        and any(obs[p + "c3_id"] != obs[p + "d1_id"] for p in MODES.values())
    ):
        raise ValueError("Unexpected SQL edit")


def tables(data):
    observations = read_rows(data)
    base = baseline()
    for source, obs in zip(base, observations, strict=True):
        aligned(source, obs)
    report, comparisons, activity = [], [], []
    for d, (n, ans, _shared, _families) in SPLITS.items():
        src = [r for r in base if r["dataset"] == d]
        cases = [r for r in observations if r["dataset"] == d]
        if len(cases) != n or sum(int(r["answerable"]) for r in src) != ans:
            raise ValueError("Invalid split")
        times = sorted(Decimal(c["ms"]) for c in cases)
        checks = Counter(c["validation"] for c in cases)
        activity.append(
            dict(
                dataset=d,
                n=n,
                checked=sum(int(c["checks"]) > 0 for c in cases),
                changed=checks["changed"],
                replaced=sum(int(c["replaced"]) for c in cases),
                ambiguous=sum(int(c["ambiguous"]) for c in cases),
                fallback=checks["fallback"],
                budget=checks["budget"],
                mask_fallback=sum(bool(c["fallback"]) for c in cases),
                ms_median=median(times),
                ms_p95=times[math.ceil(n * 0.95) - 1],
                ms_total=sum(times),
                fresh_sql=sum(
                    max(
                        int(c[p + v + "_id"])
                        for p in MODES.values()
                        for v in CONDITIONS
                    )
                    for c in cases
                ),
            )
        )
        for mode, prefix in MODES.items():
            groups = {}
            for v in CONDITIONS:
                key = prefix + v
                rows = [
                    dict(r, variant=v, status=c[key], full_match=c[key + "_full"])
                    for r, c in zip(src, cases, strict=True)
                ]
                changed = sum(c[key + "_id"] != c[prefix + "c3_id"] for c in cases)
                report.append(
                    dict(
                        dataset=d,
                        mode=mode,
                        variant=v,
                        distinct_from_c3=changed,
                        **metrics(rows),
                    )
                )
                groups[v] = rows
            for a, b in (("c3", "d1"), ("c3", "nocase"), ("nocase", "d1")):
                for name in ("answerable", "shared", "distinct", "unanswerable"):

                    def include(r, subset=name):
                        if subset == "unanswerable":
                            return r["answerable"] == "0"
                        return r["answerable"] == "1" and (
                            subset == "answerable"
                            or (r["shared"] == "1") == (subset == "shared")
                        )

                    x, y = ([r for r in groups[v] if include(r)] for v in (a, b))
                    pair = paired(x, y)
                    lo, hi = (None, None)
                    if name == "answerable":
                        lo, hi = (
                            cluster_ci(x, y)
                            if pair["gained"] or pair["lost"]
                            else (0.0, 0.0)
                        )
                    comparisons.append(
                        dict(
                            dataset=d,
                            mode=mode,
                            before=a,
                            after=b,
                            subset=name,
                            **pair,
                            lo95=lo,
                            hi95=hi,
                            status_changes=sum(
                                left["status"] != r["status"]
                                for left, r in zip(x, y, strict=True)
                            ),
                            hits_before=sum(
                                r["status"] in ("correct_sql", "correct_abstention")
                                for r in x
                            ),
                            hits_after=sum(
                                r["status"] in ("correct_sql", "correct_abstention")
                                for r in y
                            ),
                        )
                    )
    return {
        "metrics.csv": csv_bytes(report),
        "paired.csv": csv_bytes(comparisons),
        "validation.csv": csv_bytes(activity),
    }


def verify(study=STUDY):
    manifest = json.loads((study / "manifest.json").read_text())
    if manifest["source"] != sha((SOURCE / "manifest.json").read_bytes()):
        raise ValueError("Source study changed")
    for name, h in manifest["files"].items():
        if sha((study / name).read_bytes()) != h:
            raise ValueError(name)
    for k, v in tables((study / "outcomes.csv").read_bytes()).items():
        if v != (study / k).read_bytes():
            raise ValueError(k)
    print("Verified 3,578 paired cases, both scoring modes and external contrasts.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=STUDY)
    verify(parser.parse_args().study)
