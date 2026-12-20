"""Supplementary replay for the conservative whole-statement case guard."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from healthbench.run import read
from healthbench.prepare import ROOT, digest
from .external_d1 import OUT, PLAN, identity, normalized, sources
from .external_d1_tables import CONDITIONS, tables
from .tables import csv_bytes
from .d1_tables import read_rows
from .transfer import load, validated, scorer, CLOCK
from .transfer_score import gold_index, score


def recover(sql, checks, post, control=False):
    primary, restored, fallback = normalized(sql, checks, post, control)
    if not fallback:
        return primary, restored
    if "%Y" not in primary:
        raise ValueError("Unexpected normalization fallback")
    masked = sql
    literals = []
    for i, (a, b) in enumerate(
        sorted({(c["start"], c["end"]) for c in checks}, reverse=True)
    ):
        marker = f"'__year_case_{i}__'"
        if marker in sql.lower():
            raise ValueError("Marker collision")
        literals.append((marker, sql[a:b]))
        masked = (
            masked[:a] + marker + (" COLLATE NOCASE" if control else "") + masked[b:]
        )
    low = preserved = post(masked, current_time=CLOCK)
    for marker, value in literals:
        if low.count(marker) != 1:
            raise ValueError("Marker missing")
        low = low.replace(marker, value.lower())
        preserved = preserved.replace(
            marker, "".join(ch if ch.isascii() else ch.lower() for ch in value)
        )
    if low != primary:
        raise ValueError("Round trip failed")
    return primary, preserved


def replay(out):
    for line in (PLAN / "addendum.sha256").read_text().splitlines():
        h, p = line.split(maxsplit=1)
        if digest(ROOT / p) != h:
            raise ValueError(p)
    items, _ = load()
    src = sources(items)
    data = read_rows((PLAN / "outcomes.csv").read_bytes())
    post, process = scorer()
    with ThreadPoolExecutor(4) as pool:
        gold = gold_index(items, validated(items), post, process, pool)

        def one(pair):
            case, row = pair
            if not row["fallback"]:
                return None
            pred, _ = src[case.key]
            rec = read(out / "validated" / (case.key + ".json"))
            controls = {}
            candidates = {}
            for v in CONDITIONS:
                sql = rec["sql"] if v == "d1" else pred["sql"]
                before, after = recover(
                    sql, rec["grounding"]["checks"], post, v == "nocase"
                )
                controls[before] = (row[v], row[v + "_full"], row[v + "_id"])
                candidates[v] = after
            result = dict(dataset=case.dataset, ordinal=case.id)
            for v, sql in candidates.items():
                if sql not in controls:
                    status, full = score(
                        case, dict(pred, sql=sql), gold[case.key], identity, process
                    )
                    controls[sql] = (status, str(int(full)), str(len(controls)))
                key = "case_" + v
                result[key], result[key + "_full"], result[key + "_id"] = controls[sql]
            return result

        return [r for r in pool.map(one, zip(items, data, strict=True)) if r]


def recompute(extra):
    rows = read_rows((PLAN / "outcomes.csv").read_bytes())
    supplements = iter(extra)
    for row in rows:
        if not row["fallback"]:
            continue
        fix = next(supplements)
        if (fix["dataset"], fix["ordinal"]) != (row["dataset"], row["ordinal"]):
            raise ValueError("Wrong supplementary case")
        row.update(fix)
    if next(supplements, None) is not None:
        raise ValueError("Unexpected supplementary case")
    return tables(csv_bytes(rows))["paired.csv"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=OUT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    additions = replay(args.runs)
    result = recompute(additions)
    for name, data in (
        ("year_cases.csv", csv_bytes(additions)),
        ("year_pairs.csv", result),
    ):
        with (args.out / name).open("xb") as file:
            file.write(data)
