"""Export non-textual RSQ-1 outcome measurements. Never replace prior results."""

import argparse
import json
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import read
from .robust_prepare import checked, PLAN, SOURCES
from .robust_tables import SCENARIOS, PREVIOUS, tables, verify
from .tables import csv_bytes, sha


def flags(sql):
    from sqlglot import exp, parse_one

    tree = parse_one(sql, read="sqlite")
    insensitive = (
        any(e.expression.name.lower() == "nocase" for e in tree.find_all(exp.Collate))
        or tree.find(exp.Lower, exp.Upper, exp.Like) is not None
    )
    order_limit = any(
        x.args.get("order") and x.args.get("limit") for x in tree.find_all(exp.Select)
    )
    return {
        "case_ops": int(insensitive),
        "extreme": int(tree.find(exp.Min, exp.Max) is not None),
        "order_limit": int(order_limit),
    }


def export(out, study):
    checked(out)
    execution = read(out / "execution.json")
    if execution["hash"] != digest(PLAN / "execution.sha256"):
        raise ValueError("Execution change")
    pairs = []
    features = []
    checks = []
    for db, src in SOURCES.items():
        cache = out / f"{db}.json"
        if digest(cache) != read(out / "prepared.json")[db]:
            raise ValueError("Source SQL changed")
        for pair in read(cache):
            features.append(
                {
                    "case": pair["case"],
                    **{
                        side + "_" + name: v
                        for side in ("gold", "sql")
                        for name, v in flags(pair[side]).items()
                    },
                }
            )
        control = read(out / f"result-{db}-original.json")
        h = digest(src)
        for s in SCENARIOS:
            receipt = read(out / f"{db}-{s}.json")
            if receipt["source"] != h or receipt["sha256"] != digest(
                out / f"{db}-{s}.sqlite"
            ):
                raise ValueError("Changed database")
            checks.append(dict(dataset=db, scenario=s, affected_rows=receipt["rows"]))
            record = read(out / f"result-{db}-{s}.json")
            if record.keys() != control.keys():
                raise ValueError("Pair mismatch")
            for k, r in record.items():
                pairs.append(
                    dict(
                        dataset=db,
                        case=k,
                        scenario=s,
                        control=control[k]["state"],
                        **{
                            field: r.get(field, "")
                            for field in (
                                "state",
                                "detail",
                                "changed_ref",
                                "changed_pred",
                                "gold_shape",
                                "pred_shape",
                            )
                        },
                    )
                )
    files = {"pairs.csv": csv_bytes(pairs), "interventions.csv": csv_bytes(checks)}
    files["features.csv"] = csv_bytes(features)
    files.update(tables(files["pairs.csv"], files["features.csv"]))
    files.update(
        {
            name: (PLAN / name).read_bytes()
            for name in [
                "sensitivity.md",
                "protocol.md",
                "environment.txt",
                "inputs.sha256",
                "execution.md",
                "execution.sha256",
            ]
        }
    )
    manifest = dict(
        source=digest(PREVIOUS / "manifest.json"),
        workers=execution["workers"],
        files={name: sha(v) for name, v in files.items()},
        scripts={
            p.name: digest(p) for p in sorted(Path(__file__).parent.glob("robust_*.py"))
        },
    )
    files["manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()
    study.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        if (study / name).exists() and (study / name).read_bytes() != data:
            raise ValueError("Existing artifact: " + name)
    for name, data in files.items():
        if not (study / name).exists():
            (study / name).write_bytes(data)
    verify(study)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--study", type=Path, required=True)
    args = p.parse_args()
    export(args.out, args.study)
