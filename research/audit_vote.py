"""Private, reference-free collection of question-local result equivalence classes."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import sqlite3
import time

from healthbench.database import execute
from healthbench.prepare import ROOT, digest
from healthbench.run import read, freeze
from .audit_tables import STUDY, RUNS, verify_inputs, csv_bytes, HIT
from .robust_run import fingerprint
from .semantic import read_inputs
from .transfer import answer_hash
from .variability_freeze import collect
from .variability_generate import private


def run_case(job):
    case, i, post, process, signature, sqls = job
    results = []
    ids = {}
    for sql in sqls:
        if not sql:
            results.append(("0", None))
            continue
        try:
            rows = execute(case.db, post(sql), 30 if case.db.stem == "mimic_iv" else 60)
            code = ids.setdefault(fingerprint(rows), str(len(ids) + 1))
            results.append((code, process(rows)))
        except (sqlite3.Error, ValueError, OverflowError):
            results.append(("error", None))
    # Grade only after establishing all equivalence classes.
    answerable = case.gold is not None
    row = dict(dataset=case.db.stem, ordinal=i)
    for j, (code, result) in enumerate(results, 1):
        if code == "error":
            label = "sql_error"
        elif code == "0":
            label = "missed" if answerable else "correct_abstention"
        elif not answerable:
            label = "unanswerable_attempt"
        else:
            hit = (
                answer_hash(result) == signature
                if signature
                else result == process(case.answer)
            )
            label = HIT if hit else "wrong_result"
        row[f"id{j}"] = code
        row[f"status{j}"] = label
    return row


def replay(out, luna):
    verify_inputs()
    out = private(out)
    out.mkdir(mode=0o700, exist_ok=True)
    data, receipt = collect(luna)
    if (
        data != (RUNS / "outcomes.csv").read_bytes()
        or receipt["predictions"] != read(RUNS / "manifest.json")["predictions"]
    ):
        raise ValueError("Changed Luna inputs")
    freeze(
        out / "vote.json",
        dict(
            protocol=digest(STUDY / "vote.md"),
            source=digest(Path(__file__)),
            workers=10,
        ),
    )
    jobs = {}
    for case, i, _, _, r1, post, process, h in read_inputs():
        name = case.key + ".json"
        sqls = [
            r1.get("sql"),
            *(read(luna / rep / "scores" / name).get("sql") for rep in ("r2", "r3")),
        ]
        jobs.setdefault(case.db.stem, []).append((case, i, post, process, h, sqls))
    all_rows = []
    with ThreadPoolExecutor(10) as pool:
        for db, panel in jobs.items():
            path = out / f"vote-{db}.json"
            start = time.monotonic()
            if not path.exists():
                freeze(path, list(pool.map(run_case, panel)))
            results = read(path)
            print(
                db,
                len(results),
                round(time.monotonic() - start, 1),
                Counter(r["status1"] for r in results),
                flush=True,
            )
            all_rows.extend(results)
    verify_inputs()
    with (out / "votes.csv").open("xb") as f:
        f.write(csv_bytes(all_rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--luna", type=Path, default=ROOT / "runs/variability-2026-12-20"
    )
    args = parser.parse_args()
    os.umask(0o077)
    replay(args.out, args.luna)
