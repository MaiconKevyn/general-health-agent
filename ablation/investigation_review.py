"""Replay decisions from sealed calls and attach the existing candidate scores."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import sqlite3
from statistics import median
from math import ceil

from healthbench.adapters import digest
from healthbench.config import PAIR_SELECTORS
from . import investigate as study, report
from .investigate import MODEL, require
from .journal import Journal, fingerprint, price, response
from .replay import REFUSED
from .selection_review import events

HISTORY = "f297eb07abbc1b3e7d72bc1451fa107b1d61bd25564db712289f00d53481256f"
PAIRS = "dd66e230d54a3cc86cf2bf0636d7b15c4908982a5f6fd64aaec24de4bf83b75a"
BASE = "h14_nodoc"
CONTROL, ACTIVE = PAIR_SELECTORS


class Reader(Journal):
    """Never set pragmas or create tables in a closed collection."""

    def __init__(self, db):
        self.db = db


def verify(log, samples):
    frozen = log.get("audit", ACTIVE)
    require(
        frozen
        and frozen["archive"] == study.SEAL
        and frozen["model"] == MODEL
        and frozen["databases"] == study.SNAPSHOTS
        and frozen["cap"] == study.CAP,
        "Unrecognized experiment",
    )
    require(
        all(
            digest(study.ROOT / name) == value
            for name, value in frozen["files"].items()
        ),
        "Use the frozen implementation",
    )
    require(log.get("seal", "generation") == study.seal(log), "Generation not sealed")
    paid = events(log.db, "call")
    require(paid.keys() == events(log.db, "intent").keys(), "Unresolved request")
    require(
        all(
            v["model"] == MODEL and price(v) is not None and price(v) == v["usd"]
            for v in paid.values()
        ),
        "Unverified cost",
    )
    require(sum(v["usd"] for v in paid.values()) <= study.CAP, "Cap exceeded")
    usage = defaultdict(list)
    records = {}
    for key, (_, stage) in samples.items():
        if stage["check"]["route"] != "review":
            continue
        context = study.inv.options(stage["pair"], stage["check"])
        observation = log.get("observation", key)
        plan = {}

        def ask(label, req, key=key, plan=plan):
            record = paid.pop(f"{key}/{label}/{fingerprint(req)}")
            usage[key.split("/")[0]].append((label, record))
            answer = study.inv.decode(response(record), req)
            if label == "plan" and answer:
                plan.update(answer)
            return answer

        choices = study.decisions(
            MODEL,
            context,
            stage["pair"]["reverse"],
            ask,
            lambda _, observation=observation: observation,
        )
        require(choices == log.get("decision", key), "Changed decision")
        records[key] = dict(
            choices=choices, tool=plan.get("tool", "no_plan"), observation=observation
        )
    require(not paid and len(records) == 89, "Missing cases or unmatched requests")
    return records, usage


def score(samples, records, paired):
    source = report.RESULTS / "outcomes/development.csv"
    require(
        digest(source) == HISTORY and digest(paired) == PAIRS,
        "Historical outcomes changed",
    )
    old = report.Run("development", report.read(source))
    prior = {r["dataset"] + "/" + r["pair"]: r for r in report.read(paired)}
    require(samples.keys() == prior.keys(), "Unmatched H.21 pairs")
    rows = []
    stats = defaultdict(Counter)
    for key, (_, stage) in samples.items():
        name, index = key.split("/")
        prior_row = prior[key]
        reviewed = prior_row["route"] == "review"
        require(
            stage["check"]["route"] == prior_row["route"]
            and reviewed == (key in records),
            "Eligibility changed",
        )
        candidates = {k: old.cells[name, k][index] for k in (BASE, "d1", "h21")}
        if reviewed:
            expected = "d1" if stage["pair"]["reverse"] else BASE
            require(prior_row["a"] == expected, "A/B order mismatch")
        chosen = candidates[prior_row["selected"]]
        require(
            chosen["status"] == prior_row["status"] == candidates["h21"]["status"],
            "Prior selection mismatch",
        )
        require(
            all(
                (stage["pair"][side] is None) == (candidates[arm]["status"] in REFUSED)
                for side, arm in (("base", BASE), ("other", "d1"))
            ),
            "Abstention mismatch",
        )
        record = records.get(key, {})
        for arm in PAIR_SELECTORS:
            switch = record.get("choices", {}).get(arm) == "switch"
            candidates[arm] = candidates["d1" if switch else BASE]
        if reviewed:
            new, old_score = [int(candidates[k]["correct"]) for k in (ACTIVE, CONTROL)]
            obs = record["observation"]
            for group in ("all", record["tool"]):
                count = stats[name, group]
                count["pairs"] += 1
                count["ok"] += obs["status"] == "ok"
                count["switch_control"] += record["choices"][CONTROL] == "switch"
                count["switch_active"] += record["choices"][ACTIVE] == "switch"
                count["different_sql"] += candidates[ACTIVE] is not candidates[CONTROL]
                count["gains"] += new > old_score
                count["losses"] += new < old_score
        rows.extend(dict(r, config=arm) for arm, r in candidates.items())
    require(len(rows) == 3000, "Expected five outcomes per question")
    return rows, [dict(dataset=d, tool=t, **stats[d, t]) for d, t in sorted(stats)]


def coverage(rows, records):
    """Retrospective diagnostics. No outcomes are used to select pairs."""
    run = report.Run("investigation", rows)
    for name in report.DATASETS:
        totals = Counter()
        for key, record in records.items():
            if not key.startswith(name + "/"):
                continue
            index = key.split("/")[1]
            obs = record["observation"]

            def visible(s):
                if isinstance(s, dict):
                    return any(visible(v) for v in s.values())
                return s != "withheld"

            totals["eligible"] += 1
            totals["unavailable"] += obs["status"] != "ok"
            totals["suppressed"] += obs["status"] == "ok" and not visible(
                obs["summary"]
            )
            totals["band"] += obs["status"] == "ok" and visible(obs["summary"])
            if run.cells[name, BASE][index]["answerable"] == "0":
                totals["unanswerable"] += 1
                continue
            base, other, control, active = [
                int(run.cells[name, k][index]["correct"])
                for k in (BASE, "d1", CONTROL, ACTIVE)
            ]
            totals["both_wrong"] += not (base or other)
            totals["both_right"] += base and other
            totals["only_one"] += base != other
            totals["control_on_unique"] += (base != other) and control
            totals["active_on_unique"] += (base != other) and active
        yield dict(dataset=name, unanswerable=totals.pop("unanswerable", 0), **totals)


def costs(usage):
    for name in report.DATASETS:
        for label in ("plan", CONTROL, ACTIVE):
            calls = [v for k, v in usage[name] if k == label]
            times = sorted(v["elapsed_s"] for v in calls)
            yield dict(
                dataset=name,
                stage=label,
                calls=len(calls),
                inputs=sum(v["usage"]["prompt_tokens"] for v in calls),
                outputs=sum(v["usage"]["completion_tokens"] for v in calls),
                usd=f"{sum(v['usd'] for v in calls):.9f}",
                median_s=f"{median(times):.3f}",
                p95_s=f"{times[ceil(len(times) * 0.95) - 1]:.3f}",
            )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("archive", "paired", "out"):
        p.add_argument("--" + k, type=Path, required=True)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    samples = study.historical(args.archive)
    with closing(
        sqlite3.connect(
            (args.out / "journal.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as db:
        log = Reader(db)
        records, usage = verify(log, samples)
        generation = study.seal(log)
        audit = fingerprint(log.get("audit", ACTIVE))
    rows, counts = score(samples, records, args.paired)
    costs_table = list(costs(usage))
    root = report.RESULTS
    outputs = {
        root / "outcomes/investigation.csv": report.dump(rows),
        root / "investigation/usage.csv": report.dump(costs_table),
        root / "investigation/probes.csv": report.dump(counts),
        root / "investigation/coverage.csv": report.dump(list(coverage(rows, records))),
    }
    for path, text in outputs.items():
        if args.write and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        require(path.read_text() == text, f"Different export: {path.name}")
    print("3000 scores verified", audit, generation)
    print("USD", sum(float(c["usd"]) for c in costs_table))
    print("Observations", Counter(r["observation"]["status"] for r in records.values()))
    for arm in PAIR_SELECTORS:
        print(arm, Counter(r["choices"][arm] for r in records.values()))


if __name__ == "__main__":
    main()
