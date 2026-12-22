"""Audit the full populations privately. Never load a model or produce predictions."""

import argparse
from pathlib import Path
from unittest.mock import patch

from healthbench.prepare import digest
from healthbench.run import freeze, read, validate
from . import sample_sets, sihrd9, transfer
from .variability_generate import private


def full_order(size, sample):
    selected = set(sample)
    if len(sample) != 100 or len(selected) != 100 or not selected.issubset(range(size)):
        raise ValueError("Invalid development subset")
    return [i in selected for i in range(size)]


def audit(source, db, sih_log, out):
    out = private(out)
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    snapshot = digest(db)
    if snapshot != (sihrd9.STUDY / "database.sha256").read_text().strip():
        raise ValueError("Unexpected DuckDB snapshot")
    log = sih_log.read_text()
    if (
        "400 referências executadas." not in log
        or "Resultados conferidos com gold_v32.json." not in log
    ):
        raise ValueError("Run the external SIHRD9 reference audit first")
    transfer.verify()
    external = out / "transfer"
    external.mkdir()
    # The historical auditor writes to a module-level RUN. Isolate this CLI's output.
    with patch.object(transfer, "RUN", external):
        items, _ = transfer.load()
        transfer.audit(items)
        transfer.validated(items)
    receipt = read(sample_sets.STUDY / "samples.json")
    inventory = {}
    for name, spec in receipt.items():
        folder = out / name
        folder.mkdir()
        cases, labels = sample_sets.population(name, source)
        _, selected, actual = sample_sets.select(name, cases, labels)
        if actual != spec:
            raise ValueError(f"Changed source population: {name}")
        seen = full_order(len(cases), selected)
        if name == "sihrd9":
            keys = [c["id"] for c in cases]
            files = {db: snapshot}
            answerable = len(keys)
            evidence = sih_log
        else:
            keys = [c.key for c in cases]
            files = {p: digest(p) for p in sorted({c.db for c in cases})}
            answerable = sum(c.gold is not None for c in cases)
            if name in transfer.SIZES:
                evidence = external / "audit.json"
            else:
                validate(folder, cases)
                evidence = folder / "audit.json"
        # Only the evaluator may use these keys and the development flag.
        freeze(folder / "evaluation.json", dict(keys=keys, development=seen))
        inventory[name] = dict(
            n=len(keys),
            answerable=answerable,
            development=sum(seen),
            databases=len(files),
            database_hashes=sorted(files.values()),
            source=actual["source_sha256"],
            evaluation=digest(folder / "evaluation.json"),
            audit=digest(evidence),
        )
        print(name, len(keys), answerable, len(files), flush=True)
    freeze(out / "inventory.json", inventory)
    print("Population audit complete", sum(x["n"] for x in inventory.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "db", "sih-log", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    audit(args.source, args.db, args.sih_log, args.out)
