"""Verify clinical outcome alignment and export only non-textual measurements and review notes."""

import argparse
import json
from pathlib import Path

from healthbench.run import read
from healthbench.prepare import digest
from .semantic import DEV, PRIOR, OUT, PLAN, DBS, check
from .semantic_followup import code
from .semantic_probes import records, selected, key, DAYS
from .semantic_tables import tables, verify, rows
from .tables import csv_bytes, sha


def export(folder, study):
    checks = ["preflight.sha256", "probes.sha256", "followup.sha256"]
    for name in checks:
        check(name)
    cases = records(folder)
    original = [
        r
        for r in rows((DEV / "outcomes.csv").read_bytes())
        if r["variant"] == "d1" and r["dataset"] == "ehrsql"
    ]
    external = rows((PRIOR / "outcomes.csv").read_bytes())
    source = [("mimic_iv", r["ordinal"], r["status"]) for r in original] + [
        (r["dataset"], r["ordinal"], r["d1"]) for r in external
    ]
    if source != [(r["dataset"], str(r["ordinal"]), r["status"]) for r in cases]:
        raise ValueError("Changed frozen outcomes")
    strata = selected(cases)
    extra = read(folder / "followup.json")
    probes = {}
    for db in DBS:
        for days in DAYS:
            item = read(folder / f"{db}-{days}.json")
            if set(item["results"]) != {
                key(r)
                for r in cases
                if r["dataset"] == db
                and set(strata.get(key(r), [])) & {"boolean_hit", "time_hit"}
            }:
                raise ValueError("Probe set mismatch")
            probes[db, days] = item
    export = []
    for row in cases:
        item = {
            k: row[k]
            for k in (
                "dataset",
                "ordinal",
                "kind",
                "status",
                "temporal",
                "replay",
                "gold_shape",
                "pred_shape",
                "full",
                "transition",
            )
        }
        follow = extra.get(code(row), {})
        item.update(
            case=code(row),
            strata=" ".join(strata.get(key(row), [])),
            test=follow.get("test", ""),
            recovered=follow.get("match", ""),
        )
        for days in DAYS:
            item["minus" + str(days)] = probes[row["dataset"], days]["results"].get(
                key(row), ""
            )
            item["dir" + str(days)] = follow.get(str(days), "")
        export.append(item)
    data = csv_bytes(export)
    files = {
        k: (PLAN / k).read_bytes()
        for k in checks
        + ["review.tsv", "gains.tsv", "protocol.md", "followup.md", "environment.txt"]
    }
    files.update(tables(data, files["review.tsv"], files["gains.tsv"]))
    files["cases.csv"] = data
    manifest = dict(
        files={k: sha(v) for k, v in files.items()},
        checks={
            f"{d}-{days}": record["checks"] for (d, days), record in probes.items()
        },
        scripts={
            p.name: digest(p)
            for p in sorted(Path(__file__).parent.glob("semantic*.py"))
        },
    )
    files["manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()
    study.mkdir(exist_ok=True, parents=True)
    for k, v in files.items():
        if (study / k).exists() and (study / k).read_bytes() != v:
            raise ValueError("Already exists " + k)
    for k, v in files.items():
        if not (study / k).exists():
            (study / k).write_bytes(v)
    verify(study)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--study", type=Path, required=True)
    args = p.parse_args()
    export(args.out, args.study)
