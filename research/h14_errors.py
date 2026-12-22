"""Reconcile retrospective H.14 annotations with the frozen Luna pairs. No SQL or API."""

from collections import Counter
from hashlib import sha256
import json

from . import h18_tables as series
from .semantics_tables import rows
from .tables import csv_bytes

STUDY = series.STUDY.parent / "2026-12-21-h14-errors"
CONTROLS = ("c3", "d1", "f3", *(f"h{i}" for i in range(1, 14)), "h16", "h17")
GROUPS = {
    "output": ("shape", "label"),
    "values": ("missing", "value"),
    "relations": ("grain", "join"),
    "population": ("date", "filter"),
    "numeric": ("numeric",),
    "abstain": ("abstain",),
    "source": ("source",),
    "rank": ("rank",),
    "failure": ("binding", "timeout"),
    "review": ("review",),
}
CATEGORIES = {v: g for g, values in GROUPS.items() for v in values}
FILES = ("inventory.csv", "datasets.csv", "causes.csv", "groups.csv", "controls.csv")
PROBES = set(
    "age all blank case code code_distinct decimal direction domain events extra inner label literal membership metric name null numeric path positive precision scale scope sentinel split time title tokens".split()
)


def combine(data, annotations):
    result = []
    wrong = [
        r for r in data if int(r["answerable"]) and r["h14"] not in series.old.HITS
    ]
    for r, a in zip(wrong, annotations, strict=True):
        if (a["dataset"], a["pair"]) != (r["dataset"], r["pair"]):
            raise ValueError("Unpaired diagnosis")
        cause = a["cause"]
        if cause not in CATEGORIES:
            raise ValueError("Unknown cause")
        sql, output = a["sql_probe"], a["output_probe"]
        if (
            (sql and sql not in PROBES)
            or output not in {"", "columns", "first", "scale"}
            or (sql and output)
        ):
            raise ValueError("Invalid diagnostic")
        status = r["h14"]
        if (
            (cause == "abstain") != (status in series.old.MISSES)
            or (cause in ("binding", "timeout"))
            != (status not in series.old.MISSES | series.old.EXECUTED)
            or ((sql or output) and status not in series.old.EXECUTED)
        ):
            raise ValueError("Inconsistent failure")
        hits = [k for k in CONTROLS if r[k] in series.old.HITS]
        evidence = (
            "history" if hits else "probe_only" if sql or output else "unresolved"
        )
        result.append(
            dict(
                **a,
                group=CATEGORIES[cause],
                status=status,
                evidence=evidence,
                hits=len(hits),
                controls="|".join(hits),
            )
        )
    return result


def summary(data, key):
    groups = []
    for val in dict.fromkeys(x[key] for x in data):
        part = [x for x in data if x[key] == val]
        counts = Counter(x["evidence"] for x in part)
        groups.append(
            {
                key: val,
                "misses": len(part),
                "datasets": len({x["dataset"] for x in part}),
                "history": counts["history"],
                "probe_only": counts["probe_only"],
                "unresolved": counts["unresolved"],
                "sql_probe": sum(bool(x["sql_probe"]) for x in part),
                "output_probe": sum(bool(x["output_probe"]) for x in part),
            }
        )
    return groups if key == "dataset" else sorted(groups, key=lambda x: -x["misses"])


def build(annotations):
    metrics = series.verify()[0]
    data = series.combine(rows(series.STUDY / "paired.csv"))
    cases = combine(data, annotations)
    controls = []
    eligible = [r for r in data if int(r["answerable"])]
    for arm in CONTROLS:
        if {m["dataset"] for m in metrics if m["arm"] == arm} != set(
            series.old.EXPECTED
        ):
            raise ValueError("Partial control")
        gains, losses = series.changes(eligible, "h14", arm)
        controls.append(dict(arm=arm, gains=gains, losses=losses, net=gains - losses))
    return (
        cases,
        summary(cases, "dataset"),
        summary(cases, "cause"),
        summary(cases, "group"),
        controls,
    )


def blank_summary(trials):
    source = series.combine(rows(series.STUDY / "paired.csv"))
    by_key = {(r["dataset"], r["pair"]): r for r in source}
    seen = set()
    for r in trials:
        key = (r["dataset"], r["pair"])
        if key in seen or key not in by_key or r["baseline"] != by_key[key]["h14"]:
            raise ValueError("Unpaired sensitivity result")
        seen.add(key)
    result = []
    for name in series.old.EXPECTED:
        batch = [r for r in trials if r["dataset"] == name]
        eligible = [r for r in batch if int(by_key[name, r["pair"]]["answerable"])]
        for method in ("literal", "length"):
            g, lost = series.changes(eligible, "baseline", method)
            result.append(
                dict(
                    dataset=name,
                    method=method,
                    triggered=len(batch),
                    answerable=len(eligible),
                    gains=g,
                    losses=lost,
                    net=g - lost,
                    errors=sum(
                        r[method] not in series.old.EXECUTED | {"unanswerable_attempt"}
                        for r in batch
                    ),
                )
            )
    return result


def verify():
    info = json.loads((STUDY / "receipts.json").read_text())
    for path in (
        series.STUDY / "receipts.json",
        STUDY / "annotations.csv",
        STUDY / "blank_trials.csv",
    ):
        if sha256(path.read_bytes()).hexdigest() != info[path.name]:
            raise ValueError("Source drift")
    result = build(rows(STUDY / "annotations.csv"))
    for f, table in zip(FILES, result, strict=True):
        if csv_bytes(table) != (STUDY / f).read_bytes():
            raise ValueError("Table drift")
    sensitivity = blank_summary(rows(STUDY / "blank_trials.csv"))
    if csv_bytes(sensitivity) != (STUDY / "blank_summary.csv").read_bytes():
        raise ValueError("Sensitivity drift")
    return (*result, sensitivity)


if __name__ == "__main__":
    for tab in verify()[1:]:
        print(csv_bytes(tab).decode())
