"""Export an external D.1 study without questions, predictions or medical values."""

import argparse
import json
from pathlib import Path
from healthbench.prepare import digest
from healthbench.run import read
from .external_d1 import PLAN, OUT, sources
from .external_d1_tables import SOURCE, tables, verify
from .tables import sha, csv_bytes, ROOT
from .transfer import RUN, load, validated


def export(folder, out):
    fingerprint = digest(PLAN / "preflight.sha256")
    if read(folder / "plan.json") != {"plan": fingerprint}:
        raise ValueError("Wrong protocol")
    for line in (PLAN / "preflight.sha256").read_text().splitlines():
        h, path = line.split(maxsplit=1)
        if digest(ROOT / path) != h:
            raise ValueError("Different code or study")
    items, _ = load()
    validated(items)
    src = sources(items)
    records = []
    for case in items:
        name = case.key + ".json"
        result = read(folder / "scores" / name)
        pred = read(folder / "validated" / name)
        original, raw = src[case.key]
        trace = pred.pop("grounding")
        edited = pred.get("sql")
        if pred.pop("raw_sql") != original.get("sql"):
            raise ValueError("Different original")
        if "sql" in original:
            pred["sql"] = original["sql"]
        if pred != original or raw["status"] != result["c3"]:
            raise ValueError("Different generation")
        before = original.get("sql")
        changes = [c for c in trace["checks"] if c["decision"] == "replaced"]
        if bool(changes) != (before != edited) or bool(changes) != (
            trace["status"] == "changed"
        ):
            raise ValueError("Edit count")
        restored = edited
        for c in changes:
            a, b = c["start"], c["end"]
            if before[a:b].lower() != edited[a:b].lower() or before[a:b] == edited[a:b]:
                raise ValueError("Not a case edit")
            restored = restored[:a] + before[a:b] + restored[b:]
        if restored != before:
            raise ValueError("Mutation outside a literal")
        records.append(
            dict(
                **result,
                validation=trace["status"],
                checks=len(trace["checks"]),
                replaced=len(changes),
                ambiguous=sum(c["decision"] == "ambiguous" for c in trace["checks"]),
                ms=f"{trace['elapsed_s'] * 1000:.3f}",
            )
        )
    data = csv_bytes(records)
    contents = {"outcomes.csv": data, **tables(data)}
    for name in ("preflight.sha256", "environment.txt", "protocol.md"):
        contents[name] = (PLAN / name).read_bytes()
    manifest = dict(
        source=digest(SOURCE / "manifest.json"),
        audit=digest(RUN / "audit.json"),
        files={k: sha(v) for k, v in contents.items()},
        reporting={
            p.name: digest(p)
            for p in sorted(Path(__file__).parent.glob("external_d1*.py"))
        },
    )
    contents["manifest.json"] = (
        json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    ).encode()
    out.mkdir(parents=True, exist_ok=True)
    for name, value in contents.items():
        file = out / name
        if file.exists() and file.read_bytes() != value:
            raise ValueError("Destination already differs: " + name)
    for name, value in contents.items():
        if not (out / name).exists():
            (out / name).write_bytes(value)
    verify(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=OUT)
    parser.add_argument("--study", type=Path, required=True)
    args = parser.parse_args()
    export(args.runs, args.study)
