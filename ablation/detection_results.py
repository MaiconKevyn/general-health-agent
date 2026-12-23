"""Rebuild phase A metrics from anonymous priorities and previously published outcomes."""

from collections import Counter
from hashlib import sha256
from math import ceil
from statistics import median

from healthbench.diagnosis.config import DETECTORS
from . import report

CONTROL, ACTIVE = DETECTORS
ROOT = report.RESULTS / "detection"
HISTORY = "aa40056755c5edcec2dd1fff1fa4a0106534a480fbbe44dd9a75339782eb9b3e"
COHORTS = (("health", report.HEALTH, 70), ("all", report.DATASETS, 89))


def link(rows):
    path = report.RESULTS / "outcomes/investigation.csv"
    if sha256(path.read_bytes()).hexdigest() != HISTORY:
        raise ValueError("Historical outcomes changed")
    prior = report.Run("investigation", report.read(path))
    linked = {}
    for row in rows:
        d, q = row["dataset"], str(row["question"])
        key = d + "/" + q
        if key in linked:
            raise ValueError("Duplicate position")
        a, b, prev = [
            prior.cells[d, k][q] for k in ("h14_nodoc", "d1", "investigation-v1")
        ]
        if len({r["answerable"] for r in (a, b, prev)}) != 1:
            raise ValueError("Changed denominator")
        answerable = a["answerable"] == "1"
        both = answerable and a["correct"] == b["correct"] == "0"
        linked[key] = dict(
            dataset=d,
            route=row["route"],
            target=both,
            correct=prev["correct"] == "1",
            refusal=not answerable and prev["correct"] == "1",
            unanswerable=not answerable,
            both_right=answerable and a["correct"] == b["correct"] == "1",
            control=(int(row["control_min"]), int(row["control_sum"])),
            active=(int(row["active_min"]), int(row["active_sum"])),
            tie=int(row["tie_order"]),
        )
    if len(linked) != 600 or sorted(x["tie"] for x in linked.values()) != list(
        range(1, 601)
    ):
        raise ValueError("Incomplete positions")
    return linked


def metrics(items, chosen):
    targets = {k for k, r in items.items() if r["target"]}
    outside = {k for k in targets if items[k]["route"] != "review"}
    subset = items.keys() & chosen
    hits = len(targets & subset)
    risk = Counter(
        k
        for q in subset
        for k in ("correct", "refusal", "both_right", "unanswerable")
        if items[q][k]
    )
    return dict(
        n=len(items),
        targets=len(targets),
        outside=len(outside),
        selected=len(subset),
        hits=hits,
        false_positives=len(subset) - hits,
        precision=f"{hits / len(subset):.6f}" if subset else "",
        recall=f"{hits / len(targets):.6f}" if targets else "",
        outside_hits=len(outside & subset),
        both_right=risk["both_right"],
        correct_exposed=risk["correct"],
        refusals_exposed=risk["refusal"],
        unanswerable=risk["unanswerable"],
    )


def tables(rows, groups=None):
    summary, cutoffs, paired, routes = [], [], [], []
    linked = link(rows)
    for cohort, names, k in COHORTS:
        pool = {q: r for q, r in linked.items() if r["dataset"] in names}
        baseline = {q for q, r in pool.items() if r["route"] == "review"}
        if len(pool) != 100 * len(names) or len(baseline) != k:
            raise ValueError("Changed gate")
        selections = {("budget", "h21"): baseline}
        for arm, label in ((CONTROL, "control"), (ACTIVE, "active")):
            order = sorted(
                pool,
                key=lambda q: (-pool[q][label][0], -pool[q][label][1], pool[q]["tie"]),
            )
            if groups is not None and order != groups[cohort, arm]["sorted_keys"]:
                raise ValueError("Different private ranking")
            selections["budget", arm] = set(order[:k])
            selections["threshold", arm] = {q for q in order if pool[q][label][0] >= 3}
            cut = pool[order[k - 1]][label]
            above = [q for q in order if pool[q][label] > cut]
            ties = [q for q in order if pool[q][label] == cut]
            fixed = sum(pool[q]["target"] for q in above)
            hits = sum(pool[q]["target"] for q in ties)
            slots = k - len(above)
            cutoffs.append(
                dict(
                    cohort=cohort,
                    arm=arm,
                    cut_min=cut[0],
                    cut_sum=cut[1],
                    above=len(above),
                    tied=len(ties),
                    slots=slots,
                    targets_in_tie=hits,
                    low=fixed + max(0, slots - len(ties) + hits),
                    high=fixed + min(hits, slots),
                    expected_hits=f"{fixed + slots * hits / len(ties):.3f}",
                )
            )
        for (rule, arm), selected in selections.items():
            for name in ("total", *names):
                subset = {
                    q: r
                    for q, r in pool.items()
                    if name == "total" or name == r["dataset"]
                }
                summary.append(
                    dict(
                        cohort=cohort,
                        rule=rule,
                        arm=arm,
                        dataset=name,
                        **metrics(subset, selected),
                    )
                )
            for route in sorted({r["route"] for r in pool.values()}):
                items = {q: r for q, r in pool.items() if r["route"] == route}
                routes.append(
                    dict(
                        cohort=cohort,
                        rule=rule,
                        arm=arm,
                        route=route,
                        **metrics(items, selected),
                    )
                )
        for rule, old in (
            ("budget", "h21"),
            ("budget", CONTROL),
            ("threshold", CONTROL),
        ):
            new, previous = selections[rule, ACTIVE], selections[rule, old]
            gains, losses = new - previous, previous - new
            paired.append(
                dict(
                    cohort=cohort,
                    rule=rule,
                    baseline=old,
                    overlap=len(new & previous),
                    added=len(gains),
                    removed=len(losses),
                    targets_added=sum(pool[q]["target"] for q in gains),
                    targets_removed=sum(pool[q]["target"] for q in losses),
                    correct_added=sum(pool[q]["correct"] for q in gains),
                    correct_removed=sum(pool[q]["correct"] for q in losses),
                )
            )
    return {"metrics": summary, "cutoffs": cutoffs, "paired": paired, "routes": routes}


def usage(plans, saved, calls):
    for d in report.DATASETS:
        prefix = d + "/"
        paid = [r for k, r in calls.items() if k.startswith(prefix)]
        subset = [v for k, v in plans.items() if k.startswith(prefix)]
        times = sorted(r["elapsed_s"] for r in paid)
        if len(paid) != 100 or len(subset) != 100:
            raise ValueError("Missing calls")
        attempted = [s["token"] for p in subset for s in p["sides"] if "token" in s]
        done = {k for k in attempted if saved[k]["status"] == "ok"}
        covered = sum(any(s.get("token") in done for s in p["sides"]) for p in subset)
        yield dict(
            dataset=d,
            calls=len(paid),
            inputs=sum(r["usage"]["prompt_tokens"] for r in paid),
            outputs=sum(r["usage"]["completion_tokens"] for r in paid),
            usd=f"{sum(r['usd'] for r in paid):.9f}",
            median_s=f"{median(times):.3f}",
            p95_s=f"{times[ceil(len(times) * 0.95) - 1]:.3f}",
            truncated=sum(r["finish"] == "length" for r in paid),
            valid=sum(p["valid"] for p in subset),
            dropped_fields=sum(p["dropped"] for p in subset),
            no_scope=sum(s["probe"] == "no_scope" for p in subset for s in p["sides"]),
            requested=len(attempted),
            unique_probes=len(set(attempted)),
            successful=len(done),
            failed=len(set(attempted)) - len(done),
            covered_questions=covered,
        )


def signal_summary(rows, plans, saved, groups):
    """Post hoc description of the fixed selections. Never changes a ranking."""
    from healthbench.components.detection import evidence

    linked = link(rows)
    for cohort, names, k in COHORTS:
        active, control = (
            set(groups[cohort, arm]["sorted_keys"][:k]) for arm in (ACTIVE, CONTROL)
        )
        counts = {}
        for q, plan in plans.items():
            if linked[q]["dataset"] not in names:
                continue
            signals = set()
            if not plan["valid"]:
                signals.add("invalid_plan")
            for side in plan["sides"]:
                if "token" in side:
                    data = saved[side["token"]]
                    if data["status"] == "ok":
                        signals.update(evidence(side["labels"], data["counts"]))
            for signal in signals:
                values = counts.setdefault(signal, Counter())
                values["questions"] += 1
                values["targets"] += linked[q]["target"]
                values["added"] += q in active - control
                values["added_targets"] += q in active - control and linked[q]["target"]
        for signal, v in sorted(counts.items()):
            yield dict(cohort=cohort, signal=signal, **v)


def export(name, rows, verify):
    path = ROOT / (name + ".csv")
    content = report.dump(rows)
    if not verify and not path.exists():
        ROOT.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    if path.read_text() != content:
        raise ValueError("Different export: " + name)


def publish(samples, decisions, groups, plans, saved, calls, verify):
    ties = {
        key: i
        for i, key in enumerate(sorted(decisions, key=lambda q: decisions[q]["tie"]), 1)
    }
    rows = []
    for key, d in decisions.items():
        dataset, q = key.split("/")
        rows.append(
            dict(
                dataset=dataset,
                question=q,
                route=samples[key][1]["check"]["route"],
                tie_order=ties[key],
                control_min=d[CONTROL][0],
                control_sum=d[CONTROL][1],
                active_min=d[ACTIVE][0],
                active_sum=d[ACTIVE][1],
            )
        )
    data = tables(rows, groups)
    costs = list(usage(plans, saved, calls))
    export("positions", rows, verify)
    export("usage", costs, verify)
    export("signals", list(signal_summary(rows, plans, saved, groups)), verify)
    for name, values in data.items():
        export(name, values, verify)
    print("600 positions verified, USD", round(sum(float(r["usd"]) for r in costs), 9))
    for r in data["metrics"]:
        if r["dataset"] == "total":
            print(
                *(
                    r[k]
                    for k in (
                        "cohort",
                        "rule",
                        "arm",
                        "selected",
                        "hits",
                        "outside_hits",
                        "correct_exposed",
                        "refusals_exposed",
                    )
                )
            )


def main():
    for name, values in tables(report.read(ROOT / "positions.csv")).items():
        export(name, values, True)
    print("Verified diagnostic tables for 600 positions")


if __name__ == "__main__":
    main()
