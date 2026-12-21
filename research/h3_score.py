"""Evaluate changed SQL once. Reuse the paired draft outcome for unchanged SQL."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from healthbench.linking.coverage import feedback
from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import h1, h1_score, h2, h2_score, h3, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes


def outcome(out, name, i, case_args, receipts, db=None, judge=None):
    path = h2.prediction(out, name, i)
    check = h3.location(out, name, i, "checks")
    review = h3.location(out, name, i, "reviews")
    draft = read(path)
    stamp = read(check)
    report = stamp["report"]
    flags = feedback(report)
    before = read(path.parent / "scores" / path.name)
    if before["response"] != stamp["draft"] or bool(flags) != review.exists():
        raise ValueError("Unpaired review")
    for file in (path, check, review) if flags else (path, check):
        if receipts[str(file.relative_to(out))] != digest(file):
            raise ValueError("Response altered")
    final = draft
    retry = None
    if flags:
        rec = read(review)
        if rec["checks"] != digest(check):
            raise ValueError("Stale review")
        retry = rec["result"]
        if not retry.get("invalid"):
            final = retry
    changed = final.get("sql") != draft.get("sql")
    result = before["outcome"]
    if changed:
        dest = h3.location(out, name, i, "final")
        if not dest.exists():
            case, ref, catalog = case_args
            new = h1_score.assess(case, ref, final, catalog, db, judge)
            freeze(dest, dict(review=digest(review), outcome=new))
        rec = read(dest)
        if rec["review"] != digest(review):
            raise ValueError("Stale final score")
        result = rec["outcome"]
    row = dict(
        dataset=name,
        pair=i + 1,
        joins=report["joins"],
        probed=len(report["checks"]),
        incomplete=sum(r["partial"] for r in report["checks"]),
        probe_errors=report["failures"],
        orphan=int(any(r["missing"] for r in report["checks"])),
        fanout=int(any(r["extra"] for r in report["checks"])),
        null_loss=int(any("inner_null_loss" in r["risks"] for r in flags)),
        supplement=int(any(r["supplement"] for r in flags)),
        reviewed=int(bool(flags)),
        changed=int(changed),
        invalid_review=int(bool(retry and retry.get("invalid"))),
        probe_s=stamp["seconds"],
    )
    for arm, r in (("draft", before["outcome"]), ("h3", result)):
        row[arm] = r["status"]
        row[arm + "_cm"] = f"{r['cm']:.12f}" if r["cm"] is not None else ""
    usage = sihrd9_score.bill(draft)
    other = sihrd9_score.bill(retry) if retry else dict.fromkeys(usage, 0)
    for key in usage:
        row["draft_" + key] = usage[key]
        row["review_" + key] = other[key]
    return row


def score(args):
    out = args.out
    jobs, _ = h2.load(out)
    cases = h2_score.inputs(args, jobs)
    judge = sihrd9_score.evaluator(args.source)
    config = read(out / "review-config.json")
    if config["script"] != digest(Path(h3.__file__)) or config["protocol"] != digest(
        out / "h3-protocol.json"
    ):
        raise ValueError("Review drift")
    freeze(
        out / "h3-scoring.json",
        dict(
            modules={
                p.name: digest(p)
                for p in (
                    Path(__file__),
                    Path(h1_score.__file__),
                    Path(h2_score.__file__),
                    Path(sihrd9_score.__file__),
                )
            },
            draft=digest(out / "paired.csv"),
            responses=digest(out / "responses.json"),
            reviews=digest(out / "review-receipts.json"),
        ),
    )
    receipts = read(out / "responses.json") | read(out / "review-receipts.json")
    tasks = {}
    with (
        ThreadPoolExecutor(6) as sqlite,
        ThreadPoolExecutor(1) as duck,
        connection(args.db, out) as db,
    ):
        sihrd9_score.resources(db)
        for name in h1.DATASETS:
            (out / name / "final").mkdir(exist_ok=True)
        for name, i in h2.schedule():
            pool = duck if name == "sihrd9" else sqlite
            params = (db, judge) if pool is duck else ()
            tasks[name, i] = pool.submit(
                outcome, out, name, i, cases[name, i], receipts, *params
            )
        rows = [tasks[name, i].result() for name in h1.DATASETS for i in range(100)]
    if len(receipts) != 1200 + sum(r["reviewed"] for r in rows):
        raise ValueError("Review count mismatch")
    (out / "h3-paired.csv").write_bytes(csv_bytes(rows))
    print(len(rows), "pairs", sum(r["reviewed"] for r in rows), "reviews")
