"""Diagnose execution failures behind discordant external scores. Never rescore the study."""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from healthbench.prepare import ROOT, digest
from healthbench.run import read
from .d1_tables import read_rows
from .external_d1 import OUT, PLAN, identity, normalized, sources
from .external_d1_tables import CONDITIONS, MODES, verify
from .tables import csv_bytes
from .transfer import load, validated, scorer
from .transfer_score import gold_index, score


def replay(folder):
    for line in (PLAN / "replay.sha256").read_text().splitlines():
        h, p = line.split(maxsplit=1)
        if digest(ROOT / p) != h:
            raise ValueError(p)
    verify()
    items, _ = load()
    audit = validated(items)
    src = sources(items)
    post, process = scorer()
    rows = read_rows((PLAN / "outcomes.csv").read_bytes())
    subset = []
    jobs = []
    for c, ref, row in zip(items, audit, rows, strict=True):
        statuses = {row[p + v] for p in MODES.values() for v in CONDITIONS}
        if "sql_error" not in statuses or len(statuses) == 1:
            continue
        subset.append((c, ref))
        pred = src[c.key][0]
        rec = read(folder / "validated" / (c.key + ".json"))
        group = {}
        for v in CONDITIONS:
            sql = rec["sql"] if v == "d1" else pred["sql"]
            forms = normalized(sql, rec["grounding"]["checks"], post, v == "nocase")
            for p, stmt in zip(MODES.values(), forms[:2], strict=True):
                key = p + v
                if int(row[key + "_id"]) != list(dict.fromkeys([*group, stmt])).index(
                    stmt
                ):
                    raise ValueError("Wrong query")
                group.setdefault(stmt, []).append(key)
        for stmt, keys in group.items():
            jobs.append((c, dict(pred, sql=stmt), row[keys[0]], keys))
    with ThreadPoolExecutor(8) as pool:
        gold = gold_index(
            [c for c, r in subset], [r for c, r in subset], post, process, pool
        )

        def run(job):
            c, pred, previous, keys = job
            start = time.monotonic()
            status, _ = score(c, pred, gold[c.key], identity, process)
            return dict(
                dataset=c.dataset,
                ordinal=c.id,
                conditions=" ".join(keys),
                previous=previous,
                replay=status,
                seconds=round(time.monotonic() - start, 4),
            )

        return list(pool.map(run, jobs))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=OUT)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    records = replay(args.runs)
    with args.out.open("xb") as fp:
        fp.write(csv_bytes(records))
