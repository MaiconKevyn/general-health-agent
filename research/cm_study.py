"""Recompute CM for the five published configurations from private SQL files."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from math import fsum
from pathlib import Path

from healthbench.cm import component_match
from healthbench.run import read
from .mini_generate import inventory, private
from .mini_tables import SIZES
from .tables import ROOT, csv_bytes

STUDY = ROOT / "experiments/2026-12-20-cm"
COLUMNS = ("luna_a", "luna_c3", "luna_d1", "mini_c3", "mini_d1")


def inputs():
    cases, _ = inventory()
    counts = Counter()
    signatures = defaultdict(sha256)

    def record(folder, filename):
        content = (runs / folder / filename).read_bytes()
        digest = sha256(content).hexdigest()
        # Preserve each historical manifest's concatenation convention.
        token = digest if folder.startswith("baseline") else f"{filename} {digest}\n"
        signatures[folder].update(token.encode())
        return json.loads(content)

    runs = ROOT / "runs"
    for case in cases:
        ds = "mimic_iv" if case.dataset == "ehrsql" else case.dataset
        counts[ds] += 1
        ext = ds in ("mimic_iii", "eicu")
        folders = (
            "transfer-2026-12-19/a/predictions" if ext else "baseline/predictions",
            "d1-transfer-2026-12-19/validated" if ext else "baseline-d1/predictions",
            "mini-2026-12-20/scores",
        )
        a, luna, mini = records = [record(f, f"{case.key}.json") for f in folders]
        if any(r["key"] != case.key for r in records) or [
            r["model"] for r in records
        ] != ["gpt-6-luna", "gpt-6-luna", "gpt-5.4-mini-2026-03-17"]:
            raise ValueError("Unexpected prediction key or model")
        if case.gold is not None:
            yield (
                ds,
                counts[ds],
                case.gold,
                (a["sql"], luna["raw_sql"], luna["sql"], mini["raw_sql"], mini["sql"]),
            )

    if {f: h.hexdigest() for f, h in signatures.items()} != read(STUDY / "inputs.json"):
        raise ValueError("Changed CM inputs")


def assess(item):
    ds, ordinal, gold, sqls = item
    scores = {sql: component_match(gold, sql) for sql in dict.fromkeys(sqls)}
    return dict(
        dataset=ds,
        ordinal=ordinal,
        **{k: scores[s] for k, s in zip(COLUMNS, sqls, strict=True)},
    )


def aggregate(rows):
    groups = defaultdict(list)
    seen = set()
    for row in rows:
        key = row["dataset"], row["ordinal"]
        if key in seen:
            raise ValueError("Duplicate ordinal")
        seen.add(key)
        groups[row["dataset"]].append(row)
    if {k: len(v) for k, v in groups.items()} != {k: s[1] for k, s in SIZES.items()}:
        raise ValueError("Incomplete cohort")
    for ds, items in groups.items():
        for name in COLUMNS:
            gains = losses = ties = ""
            if name.endswith("_d1"):
                raw = name.replace("_d1", "_c3")
                gains = sum(r[name] > r[raw] for r in items)
                losses = sum(r[name] < r[raw] for r in items)
                ties = len(items) - gains - losses
            yield dict(
                dataset=ds,
                variant=name,
                answerable=len(items),
                cm_pct=f"{100 * fsum(r[name] for r in items) / len(items):.6f}",
                gains=gains,
                losses=losses,
                ties=ties,
            )


def sensitivity(item):
    ds, ordinal, gold, sqls = item

    def clean(s):
        return s.rstrip().rstrip(";").rstrip() if s else s

    if component_match(gold, gold) != 1:
        raise ValueError("Reference self-match failed")
    return assess((ds, ordinal, clean(gold), tuple(map(clean, sqls))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--sensitivity",
        action="store_true",
        help="Also strip terminal semicolons on both sides",
    )
    args = parser.parse_args()
    dest = private(args.out)
    dest.mkdir(exist_ok=False, parents=True)
    with ProcessPoolExecutor(args.workers) as pool:
        items = list(inputs())
        rows = list(pool.map(assess, items, chunksize=32))
        if args.sensitivity:
            alternate = list(pool.map(sensitivity, items, chunksize=32))
            changes = Counter(
                (r["dataset"], k)
                for r, s in zip(rows, alternate, strict=True)
                for k in COLUMNS
                if r[k] != s[k]
            )
            check = [
                dict(**r, changed=changes[r["dataset"], r["variant"]])
                for r in aggregate(alternate)
            ]
            (dest / "sensitivity.csv").write_bytes(csv_bytes(check))
    summary = list(aggregate(rows))
    (dest / "cases.csv").write_bytes(csv_bytes(rows))
    (dest / "metrics.csv").write_bytes(csv_bytes(summary))


if __name__ == "__main__":
    main()
