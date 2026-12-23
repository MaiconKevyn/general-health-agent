"""Apply the frozen fallback, score only new SQL, and export anonymous outcomes."""

from collections import Counter, defaultdict
from contextlib import closing
from math import ceil
import os
from statistics import median

import duckdb
from evaluation import datasets, scorers, sihrd9
from healthbench.adapters import QueryError, digest
from healthbench.components import investigation, reconstruction
from . import reconstruct as study, report
from .investigate import require
from .journal import fingerprint, journal, response

ARMS = study.RECONSTRUCTORS
BASE = study.review.ACTIVE


def run_candidate(case, sql, duck):
    if case.dataset == "sihrd9":
        return duck.execute(sql)
    return scorers.query(case, sql)


def assess(case, rows, judge):
    if case.dataset == "sihrd9":
        return judge(case.id, rows)
    if case.gold is None:
        return "unanswerable_attempt"
    gold = scorers.query(case, case.gold)
    return "correct_sql" if scorers.equal(case, gold, rows) else "wrong_result"


def evaluate(log, key, case, sql, duck, judge, verify):
    token = f"{key}/{fingerprint(sql)}"
    saved = log.get("score", token)
    if saved:
        expected = "execution_error" if saved["status"] == "sql_error" else "apply"
        require(log.get("decision", token) == expected, "Missing decision")
        return token, saved["status"]
    require(not verify, "Missing score")
    try:
        rows = run_candidate(case, sql, duck)
    except (
        *scorers.FAILURES,
        QueryError,
        TimeoutError,
        RuntimeError,
        duckdb.Error,
        ArithmeticError,
    ):
        log.freeze("decision", token, "execution_error")
        status = "sql_error"
    else:
        log.freeze("decision", token, "apply")
        # A failing reference must stop here. It cannot cause fallback.
        status = assess(case, rows, judge)
    log.freeze("score", token, dict(status=status))
    return token, status


def choices(args, log, samples, batch):
    records = {}
    unique = set()
    judge = sihrd9.Judge(args.source)
    verify = args.action == "verify"
    with closing(sihrd9.database(args.db, args.out)) as duck:
        for name in report.DATASETS:
            cases = datasets.load(name, args.source, args.db)
            for ordinal in range(1, 101):
                key = f"{name}/{ordinal}"
                i, stage = samples[key]
                if stage["check"]["route"] != "review":
                    continue
                case = cases[i]
                context = investigation.options(stage["pair"], stage["check"])
                for arm in ARMS:
                    label = f"{key}/{arm}"
                    req = batch[label]
                    call = log.get("call", f"{label}/{fingerprint(req)}")
                    ans = investigation.decode(response(call), req)
                    reason, sql = reconstruction.screen(
                        context, ans, lambda sql, c=case: study.prior.normalize(c, sql)
                    )
                    token = status = None
                    if sql:
                        token, status = evaluate(
                            log, key, case, sql, duck, judge, verify
                        )
                        unique.add(token)
                        reason = "execution_error" if status == "sql_error" else "apply"
                    records[label] = dict(reason=reason, token=token, status=status)
                if not verify and len(records) % 20 == 0:
                    print(
                        len(records) // 2,
                        "pairs reviewed",
                        len(unique),
                        "unique proposals",
                        flush=True,
                    )
    require(
        len(records) == 178
        and set(dict(log.all("score"))) == set(dict(log.all("decision"))) == unique,
        "Unexpected scores",
    )
    return records


def export(samples, records):
    path = report.RESULTS / "outcomes/investigation.csv"
    require(digest(path) == study.HISTORY, "Changed previous outcomes")
    old = report.Run("investigation", report.read(path))
    rows = []
    counts = defaultdict(Counter)
    for key in samples:
        name, q = key.split("/")
        prev = old.cells[name, BASE][q]
        other = old.cells[name, "d1"][q]
        first = old.cells[name, study.review.BASE][q]
        rows.extend([prev, other])
        for arm in ARMS:
            record = records.get(f"{key}/{arm}")
            row = dict(prev, config=arm)
            if record:
                reason = record["reason"]
                stats = counts[name, arm]
                stats["eligible"] += 1
                stats[reason] += 1
                require(prev["refused"] == "0", "Unexpected refusal")
                if reason == "apply":
                    status = record["status"]
                    row.update(
                        status=status,
                        correct=str(int(status in scorers.CORRECT)),
                        refused="0",
                    )
                if prev["answerable"] == "1":
                    lost_both = first["correct"] == other["correct"] == "0"
                    stats["double_errors"] += lost_both
                    stats["attempted_double"] += lost_both and reason == "apply"
                    stats["rescued_double"] += lost_both and row["correct"] == "1"
                    stats["gains"] += row["correct"] > prev["correct"]
                    stats["losses"] += row["correct"] < prev["correct"]
                else:
                    stats["unanswerable"] += 1
            rows.append(row)
    fields = "eligible unanswerable keep invalid uncited invalid_sql duplicate execution_error apply double_errors attempted_double rescued_double gains losses".split()
    require(
        len(rows) == 2400 and sum(v["eligible"] for v in counts.values()) == 178,
        "Incomplete export",
    )
    return rows, [
        dict(dataset=d, arm=arm, **{k: v[k] for k in fields})
        for (d, arm), v in sorted(counts.items())
    ]


def costs(log):
    grouped = defaultdict(list)
    for key, call in log.all("call"):
        name, _, arm, _ = key.split("/")
        grouped[name, arm].append(call)
    for (name, arm), calls in sorted(grouped.items()):
        times = sorted(c["elapsed_s"] for c in calls)
        yield dict(
            dataset=name,
            arm=arm,
            calls=len(calls),
            inputs=sum(c["usage"]["prompt_tokens"] for c in calls),
            outputs=sum(c["usage"]["completion_tokens"] for c in calls),
            usd=f"{sum(c['usd'] for c in calls):.9f}",
            median_s=f"{median(times):.3f}",
            p95_s=f"{times[ceil(len(times) * 0.95) - 1]:.3f}",
        )


def main():
    args = study.arguments(["score", "verify"])
    samples = study.prior.historical(args.archive)
    with journal(args.out) as log:
        batch = study.requests(args, samples)
        require(
            log.get("audit", study.ACTIVE) == study.manifest(batch), "Changed inputs"
        )
        seal = study.seal(log, batch)
        require(log.get("seal", "generation") == seal, "Unsealed responses")
        records = choices(args, log, samples, batch)
        checksum = fingerprint([seal, records])
        if args.action == "score":
            log.freeze("seal", "decisions", checksum)
        require(log.get("seal", "decisions") == checksum, "Changed decisions")
        rows, stats = export(samples, records)
        usage = list(costs(log))
        print(log.count("score"), "unique proposals", checksum)
    outputs = {
        "outcomes/reconstruction.csv": rows,
        "reconstruction/coverage.csv": stats,
        "reconstruction/usage.csv": usage,
    }
    for name, data in outputs.items():
        path = report.RESULTS / name
        text = report.dump(data)
        if args.action == "score" and not path.exists():
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_text(text)
        require(path.read_text() == text, "Changed public outcomes")
    print("2400 outcomes verified", sum(float(c["usd"]) for c in usage), "USD")


if __name__ == "__main__":
    os.umask(0o077)
    main()
