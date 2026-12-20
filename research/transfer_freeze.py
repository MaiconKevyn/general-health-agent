"""Validate provenance and freeze non-textual outcomes from a complete external run."""

import hashlib
from pathlib import Path
import json

from healthbench.prepare import digest
from healthbench.run import read
from .tables import COMBINED, csv_bytes, sha
from .transfer import ROOT, RUN, STUDY, VERSION, HASH, CLOCK, load, validated
from .transfer_tables import COLUMNS, tables, verify


def verify_config(v, items):
    folder = RUN / v
    cfg = read(folder / "config.json")
    original = read(STUDY / "generation.json")[v]
    for k in set(cfg) | set(original):
        # The historical runner predates the later variants. Model and
        # variant-specific modules must match the development configurations.
        if k not in ("dataset", "audit", "runner") and cfg.get(k) != original.get(k):
            raise ValueError(f"Changed generation: {v}/{k}")
    if v != "a" and cfg["runner"] != digest(ROOT / "healthbench/run.py"):
        raise ValueError("Runner changed")
    if cfg["audit"] != digest(RUN / "audit.json") or cfg["audit"] != digest(
        folder / "audit.json"
    ):
        raise ValueError("Different audit")
    if cfg["dataset"] != digest(folder / "dataset.json") or read(
        folder / "dataset.json"
    ) != dict(inputs=HASH, clock=CLOCK, cases=[c.key for c in items]):
        raise ValueError("Different dataset")
    return digest(folder / "config.json")


def freeze_results():
    items, groups = load()
    audit = validated(items)
    for line in (STUDY / "preflight.sha256").read_text().splitlines():
        h, filename = line.split(maxsplit=1)
        if digest(ROOT / filename) != h:
            raise ValueError(filename)
    expected = {x.key + ".json" for x in items}
    rows = []
    ids = set()
    configs = {}
    linked = {}
    family_ids = {
        x: i + 1 for i, x in enumerate(sorted({x for x, _ in groups.values()}))
    }
    for v in COMBINED:
        cfg = verify_config(v, items)
        pred = RUN / v / "predictions"
        scored = RUN / "scored" / v
        if any(
            {p.name for p in folder.glob("*.json")} != expected
            for folder in (pred, scored)
        ):
            raise ValueError(f"Incomplete {v}")
        signed = hashlib.sha256()
        for c, r in zip(items, audit, strict=True):
            fname = c.key + ".json"
            s = read(scored / fname)
            h = digest(pred / fname)
            if s["prediction"] != h or not s["response"] or s["response"] in ids:
                raise ValueError(f"Stale or duplicate: {v} {fname}")
            if (
                s["variant"] != v
                or s["dataset"] != c.dataset
                or s["ordinal"] != c.id
                or s["answerable"] != int(r["answerable"])
                or s["null_only"] != int(r.get("all_null", False))
                or s["over100"] != int(r.get("rows", 0) > 100)
            ):
                raise ValueError(fname)
            tag, common = groups.get(c.key, (None, False))
            if (s["family"], s["shared"]) != (family_ids.get(tag, 0), int(common)):
                raise ValueError("Invalid template")
            if v != "a" and linked.setdefault(c.key, s["linked"]) != s["linked"]:
                raise ValueError("Inconsistent candidates")
            ids.add(s["response"])
            signed.update((fname + " " + h + "\n").encode())
            rows.append({k: s[k] for k in COLUMNS})
        configs[v] = {"config": cfg, "predictions": signed.hexdigest()}
    data = csv_bytes(rows)
    files = {"outcomes.csv": data, **tables(data)}
    metadata = {
        k: digest(STUDY / k)
        for k in [
            "protocol.md",
            "agent.sha256",
            "audit.sha256",
            "generation.json",
            "preflight.sha256",
            "environment.txt",
        ]
    }
    manifest = dict(
        source=VERSION,
        inputs=HASH,
        clock=CLOCK,
        runs=configs,
        decisions=len(ids),
        audit=dict(
            sql=sum(r["answerable"] for r in audit),
            null_only=sum(bool(r.get("all_null")) for r in audit),
            over100=sum(r.get("rows", 0) > 100 for r in audit),
        ),
        files={**metadata, **{k: sha(b) for k, b in files.items()}},
        scripts={
            p.name: digest(p)
            for p in sorted(Path(__file__).parent.glob("transfer*.py"))
        },
    )
    files["manifest.json"] = (
        json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    ).encode()
    for name, content in files.items():
        path = STUDY / name
        if path.exists() and path.read_bytes() != content:
            raise ValueError(f"Existing study differs: {name}")
    for name, content in files.items():
        path = STUDY / name
        if not path.exists():
            path.write_bytes(content)
    verify()


if __name__ == "__main__":
    freeze_results()
