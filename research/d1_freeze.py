"""Verify both views of the fresh responses, then export only aggregate data and case measurements."""

import argparse
import csv
from collections import Counter
from pathlib import Path
from healthbench import d1
from healthbench.datasets import load
from healthbench.prepare import EHR, digest
from healthbench.run import fingerprint, read, save
from .d1_tables import DESIGN, build, verify
from .freeze import measurements
from .tables import (
    ROOT,
    COMBINED_STUDY,
    SIZES,
    csv_bytes,
    sha,
    verify as verify_history,
)


def audit_pair(path, other):
    raw, final = read(path), read(other)
    trace = final["grounding"]
    if final["source_sha256"] != digest(path) or final["raw_sql"] != raw.get("sql"):
        raise ValueError("D.1 input mismatch")
    if {
        k: v
        for k, v in final.items()
        if k not in ("sql", "raw_sql", "grounding", "source_sha256")
    } != {k: v for k, v in raw.items() if k != "sql"}:
        raise ValueError("Different response identity or usage")
    before, after = raw.get("sql"), final.get("sql")
    changed = before != after
    checks = trace["checks"]
    decisions = Counter(c["decision"] for c in checks)
    if changed != (trace["status"] == "changed") or changed != bool(
        decisions["replaced"]
    ):
        raise ValueError("Change and trace disagree")
    if changed:
        if not before or not after or len(before) != len(after):
            raise ValueError("Invalid literal edit")
        restored = after
        for check in checks:
            if check["decision"] != "replaced":
                continue
            a, b = check["start"], check["end"]
            if (
                before[a:b].lower() != after[a:b].lower()
                or before[a:b] == after[a:b]
                or not (before[a] == "'" and before[b - 1] == "'")
            ):
                raise ValueError("Invalid spelling change")
            restored = restored[:a] + before[a:b] + restored[b:]
        if restored != before:
            raise ValueError("Edit outside a literal")
    return dict(
        status=trace["status"],
        checks=len(checks),
        replaced=decisions["replaced"],
        ambiguous=decisions["ambiguous"],
        ms=round(1000 * trace["elapsed_s"], 3),
    )


def freeze(runs, study):
    if study.exists():
        raise FileExistsError(study)
    verify_history(COMBINED_STUDY)
    history = read(COMBINED_STUDY / "manifest.json")
    raw = runs / DESIGN["c3r"]
    final = runs / DESIGN["d1"]
    cfg = read(raw / "config.json")
    if cfg != history["runs"]["c3"]["protocol"] or read(
        final / "config.json"
    ) != d1.configuration(cfg):
        raise ValueError("Changed protocol")
    items = [c for d in SIZES for c in load(d)]
    linked = {}
    inv = fingerprint(items)
    with (COMBINED_STUDY / "outcomes.csv").open(newline="") as stream:
        records = list(csv.DictReader(stream))
    sources = dict(history["runs"])
    for v, path in (("c3r", raw), ("d1", final)):
        new, sources[v] = measurements(
            path, "c3" if v == "c3r" else v, items, inv, linked
        )
        records.extend(dict(r, variant=v) for r in new)
    annotations = EHR / "valid/annotated.json"
    templates = {r["id"]: r["template"] for r in read(annotations)}
    families = {}
    trace = []
    indexes = Counter()
    for c in items:
        indexes[c.dataset] += 1
        file = Path("predictions") / (c.key + ".json")
        stats = audit_pair(raw / file, final / file)
        family = ""
        if c.dataset == "ehrsql" and c.gold is not None:
            family = families.setdefault(templates[c.id], len(families) + 1)
        trace.append(
            dict(
                dataset=c.dataset,
                ordinal=indexes[c.dataset],
                answerable=int(c.gold is not None),
                family=family,
                **stats,
            )
        )
    data, details = csv_bytes(records), csv_bytes(trace)
    files = {"outcomes.csv": data, "trace.csv": details, **build(data, details)}
    manifest = dict(
        schema_version="d1-v1",
        runs=sources,
        history=digest(COMBINED_STUDY / "manifest.json"),
        annotations=digest(annotations),
        files={k: sha(v) for k, v in files.items()},
    )
    study.mkdir(parents=True)
    for name, content in files.items():
        (study / name).write_bytes(content)
    save(study / "manifest.json", manifest)
    verify(study)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    freeze(args.runs, args.study)
