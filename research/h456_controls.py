"""Pair historical outcomes with the same private sample ordinals. No inference."""

from collections import defaultdict
from hashlib import sha256
from pathlib import Path

from healthbench.cm import component_match
from healthbench.prepare import ROOT
from healthbench.run import read
from . import d1_tables, transfer_tables, external_d1_tables, h3_tables, sample_sets
from . import discovery_tables, inference_tables, semantics_tables
from .tables import csv_bytes

DEV = ("a", "b", "b1", "b2", "c1", "c2", "c3", "c3r", "d1")
SIH = ("c3", "d1", "e1", "e2", "e3", "e4", "e5", "f1", "f2", "f3", "f4", "f5", "f6")


def historical(source):
    data = defaultdict(dict)
    rows = semantics_tables.rows
    for module in (
        d1_tables,
        transfer_tables,
        external_d1_tables,
        discovery_tables,
        inference_tables,
        semantics_tables,
    ):
        module.verify()
    for module in (d1_tables, transfer_tables):
        for r in rows(module.STUDY / "outcomes.csv"):
            item = data[r["dataset"], int(r["ordinal"])]
            item[r["variant"]] = r["status"]
            item["answerable"] = int(r["answerable"])
    for r in rows(external_d1_tables.STUDY / "outcomes.csv"):
        item = data[r["dataset"], int(r["ordinal"])]
        if r["c3"] != item["c3"]:
            raise ValueError("C.3 drift")
        item["d1"] = r["d1"]
    for module in (discovery_tables, inference_tables, semantics_tables):
        for r in rows(module.STUDY / "paired.csv"):
            item = data["sihrd9", int(r["pair"])]
            for a in SIH:
                if a in r:
                    if r[a] != item.setdefault(a, r[a]):
                        raise ValueError("Control drift")
                    item[a + "_cm"] = r[a + "_cm"]
            item.update(c3=item["d1"], c3_cm=item["d1_cm"], answerable=1)
    previous = h3_tables.combine(rows(h3_tables.STUDY / "paired.csv"))
    controls = []
    for name in h3_tables.prior.old.EXPECTED:
        cases, positions = sample_sets.load(name, source)
        lookup = {int(r["pair"]): r for r in previous if r["dataset"] == name}
        for i, (case, pos) in enumerate(zip(cases, positions, strict=True), 1):
            item = data[name, pos + 1]
            old = lookup[i]
            if item["answerable"] != int(old["answerable"]):
                raise ValueError("Wrong stratum")
            if name == "sihrd9":
                if item["f3"] != old["f3"] or item["f6_cm"] != old["base_cm"]:
                    raise ValueError("Wrong documented sample")
            else:
                ext = name in ("eicu", "mimic_iii")
                folder = (
                    "d1-transfer-2026-12-19/validated"
                    if ext
                    else "baseline-d1/predictions"
                )
                path = ROOT / "runs" / folder / (case.key + ".json")
                pred = read(path)
                if pred["key"] != case.key or pred["model"] != "gpt-6-luna":
                    raise ValueError("D.1 mismatch")
                cm = component_match(case.gold, pred["sql"])
                item["d1_cm"] = "" if cm is None else f"{cm:.12f}"
            row = dict(dataset=name, pair=i, answerable=item["answerable"])
            for arm in dict.fromkeys((*DEV, *SIH)):
                row[arm] = item.get(arm, "")
            for arm in SIH:
                row[arm + "_cm"] = item.get(arm + "_cm", "")
            controls.append(row)
    return controls


def check_predictions():
    # Original CM manifest hashes, with distinct framing for each historical study.
    from healthbench.datasets import load
    from . import transfer

    expected = read(ROOT / "experiments/2026-12-20-cm/inputs.json")
    for folder, items in [
        (
            "baseline-d1/predictions",
            [c for d in ("spider", "bird", "ehrsql") for c in load(d)],
        ),
        ("d1-transfer-2026-12-19/validated", transfer.load()[0]),
    ]:
        h = sha256()
        for c in items:
            path = ROOT / "runs" / folder / f"{c.key}.json"
            value = sha256(path.read_bytes()).hexdigest()
            h.update(
                (
                    value if folder.startswith("baseline") else f"{path.name} {value}\n"
                ).encode()
            )
        if h.hexdigest() != expected[folder]:
            raise ValueError("D.1 predictions changed")


if __name__ == "__main__":
    import argparse
    from .variability_generate import private

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    check_predictions()
    result = csv_bytes(historical(args.source))
    dest = private(args.out) / "controls.csv"
    if dest.exists() and dest.read_bytes() != result:
        raise ValueError("Control table changed")
    dest.write_bytes(result)
