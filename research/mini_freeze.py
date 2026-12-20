"""Project a complete private run onto ordinal labels and aggregate receipts."""

import argparse
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path

from healthbench.prepare import digest
from healthbench.run import read, save
from . import mini_score
from .mini_generate import inventory, setup, private, usage, MODEL, STUDY
from .tables import csv_bytes


def fields(checks, decision):
    # Resolved schema identifiers only. Never export the compared values.
    return "|".join(
        sorted(
            {
                (c["table"] + "." + c["column"]).lower()
                for c in checks
                if c["decision"] == decision
            }
        )
    )


def collect(out):
    cases, _ = inventory()
    setup(out)
    config = read(out / "scoring.json")
    if config["script"] != digest(Path(mini_score.__file__)) or config[
        "config"
    ] != digest(out / "config.json"):
        raise ValueError("Changed scoring")
    keys = {c.key for c in cases}
    for name in ("predictions", "scores"):
        if {p.stem for p in (out / name).glob("*.json")} != keys:
            raise ValueError("Incomplete run")
    ids = set()
    signatures = {k: sha256() for k in ("predictions", "scores")}
    counts = Counter()
    rows = []
    for c in cases:
        name = c.key + ".json"
        pred = read(out / "predictions" / name)
        scored = read(out / "scores" / name)
        for k, h in signatures.items():
            signed = digest(out / k / name)
            h.update(f"{name} {signed}\n".encode())
            if k == "predictions" and signed != scored["source"]:
                raise ValueError("Changed prediction")
        if (
            pred["key"] != c.key
            or pred["response_id"] in ids
            or any(scored.get(k) != v for k, v in pred.items() if k != "sql")
            or scored["raw_sql"] != pred.get("sql")
        ):
            raise ValueError("Mismatched response")
        ids.add(pred["response_id"])
        raw, final = pred.get("sql"), scored.get("sql")
        trace = scored["grounding"]
        edits = [r for r in trace["checks"] if r["decision"] == "replaced"]
        for r in edits:
            a, b = r["start"], r["end"]
            if raw[a:b] == final[a:b] or raw[a:b].lower() != final[a:b].lower():
                raise ValueError("Unexpected edit")
            raw = raw[:a] + final[a:b] + raw[b:]
        if raw != final or bool(edits) != (trace["status"] == "changed"):
            raise ValueError("Unexplained change")
        db = "mimic_iv" if c.dataset == "ehrsql" else c.dataset
        counts[db] += 1
        u = usage(pred)
        u["usd"] = f"{u['usd']:.9f}"
        rows.append(
            dict(
                dataset=db,
                ordinal=counts[db],
                answerable=int(c.gold is not None),
                **scored["statuses"],
                validation=trace["status"],
                checks=len(trace["checks"]),
                replaced=len(edits),
                edited_fields=fields(trace["checks"], "replaced"),
                ambiguous_fields=fields(trace["checks"], "ambiguous"),
                ambiguous=sum(ch["decision"] == "ambiguous" for ch in trace["checks"]),
                elapsed_s=pred["elapsed_s"],
                local_s=trace["elapsed_s"],
                **u,
            )
        )
    data = csv_bytes(rows)
    return data, dict(
        model=MODEL,
        responses=len(ids),
        preflight=digest(STUDY / "preflight.sha256"),
        scoring=config,
        outcomes=sha256(data).hexdigest(),
        **{k: v.hexdigest() for k, v in signatures.items()},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--export", type=Path, required=True)
    args = p.parse_args()
    os.umask(0o077)
    data, manifest = collect(private(args.out))
    target = private(args.export)
    target.mkdir()
    (target / "outcomes.csv").write_bytes(data)
    save(target / "manifest.json", manifest)
    print("Verified", manifest["responses"], "distinct responses")
