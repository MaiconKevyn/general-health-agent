"""Materialize both evaluation populations without mixing their review queues."""

from collections import Counter, defaultdict
import json
from math import ceil
from statistics import median

from evaluation.scorers import CORRECT
from healthbench.adapters import digest
from healthbench.correction.config import POLICIES
from . import report
from .detection_results import COHORTS, HISTORY
from .investigate import require
from .protect import PERMISSIVE, PROTECTED, SIZE

BASE = "investigation-v1"


def apply(record, protected):
    return (
        record["verdict"] == "apply"
        if protected
        else record["status"] not in (None, "sql_error")
    )


def materialize(inputs, outcomes, cohort, names, limit):
    path = report.RESULTS / "outcomes/investigation.csv"
    require(digest(path) == HISTORY, "Changed v1 table")
    old = report.Run("investigation", report.read(path))
    rows = []
    counts = defaultdict(Counter)
    for d in names:
        for j in range(1, 101):
            key = f"{d}/{j}"
            a, b, prev = [
                old.cells[d, arm][str(j)] for arm in ("h14_nodoc", "d1", BASE)
            ]
            require(
                prev["status"] == (a, b)[inputs.baseline[key]]["status"],
                "Different v1 choice",
            )
            shared = prev["answerable"] == "1" and a["correct"] == b["correct"] == "0"
            rows.append(prev)
            for arm, (route, protected) in POLICIES.items():
                row = dict(prev, config=arm)
                stats = counts[d, arm]
                if key in inputs.queues[cohort, route]:
                    value = outcomes[key]
                    stats["eligible"] += 1
                    stats["shared"] += shared
                    stats["proposed"] += value["token"] is not None
                    stats["executable"] += apply(value, False)
                    if apply(value, protected):
                        stats["applied"] += 1
                        status = value["status"]
                        require(status not in (None, "sql_error"), "Invalid promotion")
                        row.update(
                            status=status,
                            correct=str(int(status in CORRECT)),
                            refused="0",
                        )
                        stats["rescued"] += shared and row["correct"] == "1"
                        stats["gains"] += row["correct"] > prev["correct"]
                        stats["losses"] += row["correct"] < prev["correct"]
                rows.append(row)
    require(
        len(rows) == len(names) * 400
        and all(
            sum(counts[d, arm]["eligible"] for d in names) == limit for arm in POLICIES
        ),
        "Unexpected population",
    )
    fields = "eligible shared proposed executable applied rescued gains losses".split()
    return rows, [
        dict(cohort=cohort, dataset=d, arm=arm, **{k: v[k] for k in fields})
        for (d, arm), v in sorted(counts.items())
    ]


def blocked(cohort, names, rows):
    run = report.Run(cohort, rows)
    for d in names:
        p = run.pair(d, PROTECTED, PERMISSIVE)
        ex, refusal = p[2:]
        yield dict(
            cohort=cohort,
            dataset=d,
            losses_prevented=list(ex.values()).count((1, 0)),
            gains_blocked=list(ex.values()).count((0, 1)),
            refusals_preserved=list(refusal.values()).count((1, 0)),
            refusals_lost=list(refusal.values()).count((0, 1)),
        )


def usage(calls):
    for d in report.DATASETS:
        group = [r for k, r in calls.items() if k.startswith(d + "/")]
        times = sorted(v["elapsed_s"] for v in group)
        yield dict(
            dataset=d,
            calls=len(group),
            inputs=sum(r["usage"]["prompt_tokens"] for r in group),
            outputs=sum(r["usage"]["completion_tokens"] for r in group),
            usd=f"{sum(r['usd'] for r in group):.9f}",
            median_s=f"{median(times):.3f}",
            p95_s=f"{times[ceil(len(times) * 0.95) - 1]:.3f}",
            truncated=sum(r["finish"] == "length" for r in group),
        )


def impact(inputs, outcomes):
    """Post-hoc diagnostic on the sealed permissive arm. Exclude identifiers."""
    history = report.Run(
        "investigation", report.read(report.RESULTS / "outcomes/investigation.csv")
    )
    routes = {
        (r["dataset"], r["question"]): r["route"]
        for r in report.read(report.RESULTS / "detection/positions.csv")
    }
    stats = Counter()
    for key in inputs.queues["all", POLICIES[PERMISSIVE][0]]:
        value = outcomes[key]
        if not apply(value, False):
            continue
        ctx = json.loads(inputs.batch[key]["messages"][1]["content"])
        d, q = key.split("/")
        original = sum(
            int(history.cells[d, arm][q]["correct"]) for arm in ("d1", "h14_nodoc")
        )
        change = int(value["status"] in CORRECT) - int(
            history.cells[d, BASE][q]["correct"]
        )
        stats[
            d,
            routes[d, q],
            original,
            ctx["requirements"]["support"],
            ctx["current"]["check"],
            value["issue"],
            value["verdict"],
            change,
        ] += 1
    names = "dataset route originals_correct support prior_check issue verdict change".split()
    return [dict(zip(names, key, strict=True), n=n) for key, n in sorted(stats.items())]


def publish(inputs, outcomes, calls, verify):
    require(
        len(outcomes) == SIZE == len(calls)
        and outcomes.keys() == set.union(*inputs.queues.values()),
        "Unmatched proposals",
    )
    costs = list(usage(calls))
    outputs = {"protection/usage": costs}
    decisions = Counter(
        (value["issue"], value["verdict"]) for value in outcomes.values()
    )
    outputs["protection/decisions"] = [
        dict(issue=issue, verdict=verdict, n=n)
        for (issue, verdict), n in sorted(decisions.items())
    ]
    coverage = []
    blocks = []
    for cohort, names, limit in COHORTS:
        rows, stats = materialize(inputs, outcomes, cohort, names, limit)
        suffix = "-health" if cohort == "health" else ""
        outputs["outcomes/protection" + suffix] = rows
        coverage.extend(stats)
        blocks.extend(blocked(cohort, names, rows))
        for arm in POLICIES:
            print(
                cohort,
                arm,
                "applied,rescued,gains,losses",
                *(
                    sum(v[k] for v in stats if v["arm"] == arm)
                    for k in ("applied", "rescued", "gains", "losses")
                ),
            )
    outputs["protection/coverage"] = coverage
    outputs["protection/blocked"] = blocks
    outputs["protection/impact"] = impact(inputs, outcomes)
    for name, data in outputs.items():
        path = report.RESULTS / (name + ".csv")
        content = report.dump(data)
        if not verify and not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
        require(path.read_text() == content, f"Changed public table: {name}")
    print(
        "2400 global and 1600 health rows verified. USD",
        round(sum(float(r["usd"]) for r in costs), 9),
    )
