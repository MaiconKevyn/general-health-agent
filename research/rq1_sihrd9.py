"""Audit saved Luna generations and export only ordinal outcomes. No SQL or API calls."""

import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3

from healthbench import agent, combined
from healthbench.prepare import digest
from healthbench.run import read
from . import sample_sets, sihrd9, sihrd9_score as scorer
from .ablation_runner import protocol, store
from .tables import csv_bytes

STUDY = sihrd9.STUDY
OUTPUT = STUDY.parent / "ablation/components/sihrd9.csv"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def historical(folder, jobs, cases):
    """Check all 400 against the frozen scores before selecting the sample."""
    first = read(folder / "scores/scorer.json")
    require(
        first
        == dict(
            config=digest(folder / "config.json"),
            scorer=digest(folder / "score_frozen.py"),
        ),
        "Initial scorer",
    )
    records = []
    ids = set()
    for i, (job, case) in enumerate(zip(jobs, cases, strict=True)):
        path = folder / "predictions" / f"{i}.json"
        pred = read(path)
        row = read(folder / "scores" / path.name)
        require(
            pred["model"] == sihrd9.MODEL
            and pred["ordinal"] == i
            and pred["response_id"]
            and pred["response_id"] not in ids
            and job["question"] == case["question"]
            and row["level"] == case["difficulty"]
            and row["prediction"] == digest(path),
            "Generation mismatch",
        )
        ids.add(pred["response_id"])
        require(
            row["changed"] is False
            and row["validation"]["status"] in ("skipped", "unchanged")
            and row["c3"] == row["d1"],
            "Expected identical SQL and score",
        )
        records.append(row)
    old = read(STUDY / "summary.json")
    sig = sha256("".join(r["prediction"] for r in records).encode()).hexdigest()
    require(
        sig == old["predictions_sha256"]
        and len(ids) == old["distinct_ids"] == 400
        and Counter(r["validation"]["status"] for r in records) == old["grounding"]
        and csv_bytes(scorer.measures(records)) == (STUDY / "metrics.csv").read_bytes(),
        "Historical receipt",
    )
    series = folder / "series"
    require(
        read(series / "config.json")
        == dict(
            scorer=digest(Path(scorer.__file__)),
            predictions=sig,
            baseline=digest(STUDY / "metrics.csv"),
        ),
        "Series policy",
    )
    for i, row in enumerate(records):
        if row["c3"]["status"] == "ValueError":
            # The original evaluator cached by SQL and scored each unchanged query once.
            row["c3"] = row["d1"] = read(series / f"{i}-c3.json")
    require(
        csv_bytes(scorer.measures(records)) == (STUDY / "series.csv").read_bytes(),
        "Series replay",
    )
    return records, ids


def request(ddl, job, arm):
    if arm not in ("a", "b"):
        raise ValueError("Expected A or B")
    messages = agent.messages(
        ddl, job["question"], evidence=job["evidence"] if arm == "b" else None
    )
    messages[0]["content"] = agent.SYSTEM.replace("SQLite", "DuckDB")
    return dict(
        model=sihrd9.MODEL, messages=messages, response_format=agent.FORMAT, store=False
    )


def paired(log, ddl, jobs, positions, records, ids):
    cfg = log.config
    require(
        cfg["protocol"] == "R1"
        and cfg["scope"] == "development"
        and cfg["model"] == sihrd9.MODEL
        and cfg["rep"] == 1
        and cfg["arms"] == ["a", "b"]
        and cfg["positions"] == {"sihrd9": sorted(positions)}
        and cfg["max_calls"] == log.count("attempt") == log.count("call") == 200,
        "Wrong run",
    )
    for phase in ("generation", "scoring"):
        require(log.get("complete", phase, log.identity), "Incomplete run")
        log.check_seal(phase)
    cost = 0
    for pair, i in enumerate(positions, 1):
        row = records[i]
        result = dict(
            pair=pair,
            candidates=int(bool(jobs[i]["evidence"])),
            validation=row["validation"]["status"],
            c3=row["c3"]["status"],
            d1=row["d1"]["status"],
        )
        for arm in ("a", "b"):
            key = protocol.case_key("sihrd9", i, arm)
            call = log.get(
                "call", key + "/0", [log.identity, request(ddl, jobs[i], arm)]
            )
            pred = log.get("prediction", key)
            require(
                call["id"]
                and call["id"] not in ids
                and call["model"] == sihrd9.MODEL
                and call["id"] == pred["raw"]["response_id"]
                and not pred["parent"]
                and pred["final"]["sql"] == pred["raw"].get("sql"),
                "Prediction linkage",
            )
            ids.add(call["id"])
            cost += call["usd"]
            result[arm] = log.get("score", key, [log.identity, pred])["status"]
        yield result
    require(cost <= 0.25, "Budget")
    print(f"200 calls, estimated USD {cost:.9f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("old", "run", "source", "db"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    old = args.old
    sihrd9.verify(old, args.db)
    cfg = read(old / "config.json")
    prompt = (agent.SYSTEM + combined.INSTRUCTIONS).replace("SQLite", "DuckDB")
    require(
        cfg["prompt"] == sha256(prompt.encode()).hexdigest()
        and cfg["model"] == sihrd9.MODEL
        and digest(args.db) == (STUDY / "database.sha256").read_text().strip(),
        "Database or generation drift",
    )
    cases, labels = sample_sets.population("sihrd9", args.source)
    _, positions, receipt = sample_sets.select("sihrd9", cases, labels)
    require(
        receipt == read(sample_sets.STUDY / "samples.json")["sihrd9"], "Sample drift"
    )
    jobs = read(old / "jobs.json")
    records, ids = historical(old, jobs, cases)
    with closing(
        sqlite3.connect(
            (args.run / "journal.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        log = store.Journal(db, args.run)
        data = csv_bytes(
            list(
                paired(
                    log, read(old / "schema.json")["ddl"], jobs, positions, records, ids
                )
            )
        )
        print("Protocol", log.identity)
        for name in ("generation", "scoring"):
            print(name, log.get("seal", name)["digest"])
    if args.write:
        OUTPUT.write_bytes(data)
    require(data == OUTPUT.read_bytes(), "Public outcome drift")
    print("SIHRD9", sha256(data).hexdigest())


if __name__ == "__main__":
    main()
