"""Apply the frozen vote rule to finished P9.1 queries. No provider calls.

`choose` executes the saved SQL locally and never reads a score.
`confirm` requires sealed scoring and a complete choice file.
"""

import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import csv
import json
from math import comb
from pathlib import Path
import random
import sqlite3

from healthbench import database
from healthbench.prepare import digest
from healthbench_lab import vote
from .ablation_plan import ROOT
from .ablation_runner.store import Journal, fingerprint

STUDY = ROOT / "experiments/ablation/vote"
EHR = ("h10", "d1", "h8", "h7", "h14_noind")
OTHER = ("h10_nodoc", "d1", "h8")
PRIORITY = dict(
    ehrsql=EHR, eicu=EHR, mimic_iii=EHR, sihrd9=OTHER, spider=OTHER, bird=OTHER
)
FAMILIES = dict.fromkeys(
    ("eicu", "mimic_iii"), "experiments/2026-12-19-transfer/outcomes.csv"
) | {"ehrsql": "experiments/2026-12-19-d1/trace.csv"}
CONFIRM = ("mimic_iii", "sihrd9", "spider")
SEED = 20261222
DRAWS = 10000
_duck = None


def rule():
    return fingerprint(
        [digest(Path(vote.__file__)), digest(STUDY / "protocol.md"), PRIORITY]
    )


def open_journal(folder):
    path = (folder / "journal.sqlite").resolve()
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def setup(path, spill):
    global _duck
    if path:
        import duckdb

        _duck = duckdb.connect(
            path,
            read_only=True,
            config={
                "enable_external_access": False,
                "threads": 2,
                "memory_limit": "4GB",
                "temp_directory": spill,
            },
        )


def run(job):
    db, sql = job

    def execute(query):
        if _duck is not None:
            from . import sihrd9_score

            return sihrd9_score.execute(_duck, query, vote.TIMEOUT_S, series=True)
        return database.execute(Path(db), query, vote.TIMEOUT_S)

    result = vote.candidate("", sql, execute).result
    return job, result if result == vote.ERROR else fingerprint(result)


def databases(name, source):
    """Return only each question's database path."""
    if name == "sihrd9":
        return None
    from . import sample_sets

    return [str(c.db) for c in sample_sets.population(name, source)[0]]


def choose(args):
    out = args.out / f"{args.dataset}.json"
    if out.exists():
        raise ValueError("Choices already frozen")
    arms = PRIORITY[args.dataset]
    with closing(open_journal(args.journal)) as db:
        log = Journal(db, args.journal)
        if not log.get("complete", "generation", log.identity):
            raise ValueError("Incomplete generation")
        n = len(log.config["positions"][args.dataset])
        finals = [
            {a: log.get("prediction", f"{args.dataset}/{i}/{a}")["final"] for a in arms}
            for i in range(n)
        ]
        identity = log.identity
    paths = databases(args.dataset, args.source) or [""] * n
    jobs = {
        (paths[i], f["sql"])
        for i, row in enumerate(finals)
        for f in row.values()
        if f["sql"] is not None and not f["invalid"]
    }
    duck = str(args.db) if args.dataset == "sihrd9" else None
    args.out.mkdir(parents=True, exist_ok=True, mode=0o700)
    with ProcessPoolExecutor(
        args.workers, initializer=setup, initargs=(duck, str(args.out / "spill"))
    ) as pool:
        results = dict(pool.map(run, sorted(jobs), chunksize=4))
    rows = []
    for i, row in enumerate(finals):
        options = []
        for a in arms:
            f = row[a]
            if f["invalid"]:
                result = vote.ERROR
            elif f["sql"] is None:
                result = vote.REFUSED
            else:
                result = results[paths[i], f["sql"]]
            options.append(vote.Candidate(a, f["sql"], result))
        winner, votes = vote.choose(options)
        rows.append(
            dict(
                winner=winner.name,
                votes=votes,
                valid=sum(c.result != vote.ERROR for c in options),
            )
        )
    body = dict(rule=rule(), journal=identity, dataset=args.dataset, rows=rows)
    out.write_text(json.dumps(body) + "\n")
    failed = sum(r == vote.ERROR for r in results.values())
    print(args.dataset, n, "questions", len(jobs), "queries", failed, "not executed")


def sign_test(gains, losses):
    m = gains + losses
    tail = sum(comb(m, k) for k in range(min(gains, losses) + 1))
    return min(1, 2 * tail / 2**m) if m else 1.0


def mean_effect(groups, draws=DRAWS):
    """Equal weight per dataset, resampling whole question families within each."""

    def effect(blocks):
        return 100 * sum(d for d, _ in blocks) / sum(n for _, n in blocks)

    rng = random.Random(SEED)
    point = sum(map(effect, groups)) / len(groups)
    values = sorted(
        sum(effect(rng.choices(b, k=len(b))) for b in groups) / len(groups)
        for _ in range(draws)
    )
    return point, values[int(0.025 * draws)], values[int(0.975 * draws) - 1]


def families(name):
    """Published question families, by zero-based position. None if unknown."""
    source = FAMILIES.get(name)
    if source is None:
        return {}
    with (ROOT / source).open(newline="") as f:
        return {
            int(r["ordinal"]) - 1: r["family"]
            for r in csv.DictReader(f)
            if r["dataset"] in (name, "mimic_iv" if name == "ehrsql" else name)
            and r["family"]
        }


def blocks(rows, groups):
    totals = defaultdict(lambda: [0, 0])
    for i, (new, old) in rows.items():
        block = totals[groups[i] if groups else str(i)]
        block[0] += int(new) - int(old)
        block[1] += 1
    return [tuple(totals[k]) for k in sorted(totals)]


def confirm(args):
    from .priority9_review import review

    review(args.journal, args.inventory)
    names = args.datasets
    report = dict(rule=rule(), cells=[], means=[])
    with closing(open_journal(args.journal)) as db:
        log = Journal(db, args.journal)
        effects = defaultdict(dict)
        for name in names:
            saved = json.loads((args.out / f"{name}.json").read_text())
            if saved["rule"] != report["rule"] or saved["journal"] != log.identity:
                raise ValueError("Choices do not follow the frozen rule")
            for control in PRIORITY[name][:2]:
                ex, refusal = {}, {}
                for i, row in enumerate(saved["rows"]):
                    new = log.get("score", f"{name}/{i}/{row['winner']}")
                    old = log.get("score", f"{name}/{i}/{control}")
                    pair = (new["correct"], old["correct"])
                    (ex if old["answerable"] else refusal)[i] = pair
                pairs = list(ex.values())
                gains, losses = pairs.count((True, False)), pairs.count((False, True))
                kept = list(refusal.values())
                report["cells"].append(
                    dict(
                        dataset=name,
                        control=control,
                        answerable=len(ex),
                        vote=sum(a for a, _ in pairs),
                        base=sum(b for _, b in pairs),
                        gains=gains,
                        losses=losses,
                        p=round(sign_test(gains, losses), 4),
                        unanswerable=len(kept),
                        vote_refusals=sum(a for a, _ in kept),
                        base_refusals=sum(b for _, b in kept),
                    )
                )
                role = "d1" if control == "d1" else "h10"
                effects[role][name] = blocks(ex, families(name))
    for control, groups in effects.items():
        health = [groups[n] for n in names if n not in ("spider", "bird")]
        point, low, high = mean_effect(health)
        report["means"].append(
            dict(
                control=control,
                delta_pp=round(point, 2),
                low=round(low, 2),
                high=round(high, 2),
            )
        )
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("choose", "confirm"):
        p = sub.add_parser(name)
        p.add_argument("--journal", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
        if name == "choose":
            p.add_argument("--dataset", choices=PRIORITY, required=True)
            p.add_argument("--source", type=Path)
            p.add_argument("--db", type=Path)
            p.add_argument("--workers", type=int, default=3)
        else:
            p.add_argument("--inventory", type=Path, required=True)
            p.add_argument(
                "--datasets", nargs="+", choices=PRIORITY, default=list(CONFIRM)
            )
    args = parser.parse_args()
    (choose if args.action == "choose" else confirm)(args)


if __name__ == "__main__":
    main()
