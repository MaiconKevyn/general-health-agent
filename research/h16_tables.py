"""Rebuild H.16 paired estimates with only the standard library."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median
from math import ceil

from . import h15_tables as prior, h14_tables as field_review
from .h2_tables import changes
from .h456_tables import usage as costs
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes

STUDY = prior.STUDY.parent / "2026-12-21-h16"
FILES = (
    "metrics.csv",
    "contrasts.csv",
    "usage.csv",
    "decisions.csv",
    "issues.csv",
    "routes.csv",
    "strategies.csv",
    "drafts.csv",
    "overall.csv",
)
STRATEGIES = {
    "direct",
    "exists",
    "distinct_key",
    "preaggregate",
    "separate_paths",
    "mixed",
    "abstention",
    "invalid",
}
CHANGES = field_review.CHANGES
PRESERVED = field_review.PRESERVED
ACTIVE = {"calendar", "role", "order"}
ROUTES = field_review.ROUTES
old = prior.old


def combine(results):
    data = prior.combine(rows(prior.STUDY / "paired.csv"))
    for r, x in zip(data, results, strict=True):
        if (r["dataset"], r["pair"]) != (x["dataset"], x["pair"]):
            raise ValueError("Misaligned H.16 pair")
        decision = x["decision"]
        if (
            decision not in CHANGES | PRESERVED
            or x["issue"] not in field_review.ISSUES
            or x["source"] not in {"question", "confirmed", "documented", "none"}
            or (decision in CHANGES and "none" in (x["issue"], x["source"]))
        ):
            raise ValueError("Invalid review")
        skipped = decision == "skipped"
        if (
            x["route"] not in ROUTES
            or skipped != (x["route"] not in ACTIVE)
            or int(x["input"]) <= 0
            or (not skipped and int(x["review_input"]) <= 0)
            or (
                skipped
                and any(
                    float(x["review_" + k]) for k in (*old.LEDGER, "elapsed_s", "usd")
                )
            )
        ):
            raise ValueError("Invalid activation")
        if (
            x["strategy"] not in STRATEGIES
            or not 0 <= int(x["expanding"]) <= int(x["joins"])
            or int(x["stages"]) < 0
            or not 0 <= int(x["links"]) <= 8
            or not 0 <= int(x["patterns"]) <= 12
            or not 0 <= int(x["primary"]) <= 6
        ):
            raise ValueError("Invalid planning profile")
        refused = {"missed", "abstained", "correct_abstention"}
        if (
            (x["strategy"] in {"abstention", "invalid"}) != (x["route"] == "abstention")
            or (x["initial"] in refused) != (x["status"] in refused)
            or (x["status"] in refused) != (x["strategy"] == "abstention")
        ):
            raise ValueError("Invalid abstention")
        if bool(x["initial_cm"]) != bool(int(r["answerable"])) or (
            x["initial_cm"] and not 0 <= float(x["initial_cm"]) <= 1
        ):
            raise ValueError("Invalid initial score")
        if int(r["answerable"]):
            if not 0 <= float(x["cm"]) <= 1 or x["status"] in {
                "",
                "correct_abstention",
                "unanswerable_attempt",
            }:
                raise ValueError("Invalid answerable outcome")
        elif x["cm"] or x["status"] not in {
            "correct_abstention",
            "unanswerable_attempt",
            "sql_error",
            "invalid",
        }:
            raise ValueError("Invalid unanswerable outcome")
        if decision in PRESERVED and (
            x["status"] != x["initial"] or x["cm"] != x["initial_cm"]
        ):
            raise ValueError("Unchanged query outcome drift")
        r.update(
            h16=x["status"],
            initial=x["initial"],
            initial_cm=x["initial_cm"],
            strategy=x["strategy"],
            h16_cm=x["cm"],
            decision=decision,
            route=x["route"],
            issue=x["issue"],
            source=x["source"],
        )
    return data


def summarize(results):
    metrics = list(prior.verify()[0])
    data = combine(results)
    comparisons, usage, coverage, checks = [], [], [], []
    routes = []
    strategies = []
    drafts = []
    tests = {}
    for name, n in old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        batch = [r for r in results if r["dataset"] == name]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(group) != 100 or len(a) != n:
            raise ValueError("Wrong denominator")
        statuses = Counter(r["h16"] for r in a)
        accepted = sum(statuses[k] for k in old.HITS)
        executed = sum(statuses[k] for k in old.EXECUTED)
        missed = sum(statuses[k] for k in old.MISSES)
        refused = sum(r["h16"] == "correct_abstention" for r in u)
        invalid = sum(r["h16"] == "invalid" for r in u)
        for ctrl in [m["arm"] for m in metrics if m["dataset"] == name]:
            g, lost = changes(a, ctrl, "h16")
            rg, rl = changes(u, ctrl, "h16", {"correct_abstention"})
            comparisons.append(
                dict(
                    dataset=name,
                    arm="h16",
                    control=ctrl,
                    n=n,
                    gains=g,
                    losses=lost,
                    delta_pp=f"{100 * (g - lost) / n:.4f}",
                    refusal_gains=rg,
                    refusal_losses=rl,
                )
            )
            if ctrl == "h14":
                tests[name] = mcnemar(g, lost)
        metrics.append(
            dict(
                dataset=name,
                arm="h16",
                n=n,
                accepted=accepted,
                ex=f"{100 * accepted / n:.4f}",
                cm=f"{100 * mean(float(r['h16_cm']) for r in a):.4f}",
                exact=statuses["exato"] if name == "sihrd9" else "",
                executed=executed,
                missed=missed,
                failures=n - executed - missed,
                unanswerable=len(u),
                refused=refused,
                attempts=len(u) - refused - invalid,
                invalid_u=invalid,
            )
        )
        g, lost = changes(a, "initial", "h16")
        drafts.append(
            dict(
                dataset=name,
                n=n,
                initial_accepted=sum(x["initial"] in old.HITS for x in a),
                final_accepted=accepted,
                gains=g,
                losses=lost,
                initial_cm=f"{100 * mean(float(x['initial_cm']) for x in a):.4f}",
                reviewed=sum(x["decision"] != "skipped" for x in group),
                changed=sum(x["decision"] in CHANGES for x in group),
                plans=sum(
                    x["strategy"] not in {"invalid", "abstention"} for x in batch
                ),
                with_joins=sum(int(x["joins"]) > 0 for x in batch),
                with_expansion=sum(int(x["expanding"]) > 0 for x in batch),
                multiple_stages=sum(int(x["stages"]) > 1 for x in batch),
            )
        )
        usage.append(costs(batch, name, "h16draft"))
        extra = [
            {
                k.removeprefix("review_"): v
                for k, v in x.items()
                if k.startswith("review_")
            }
            for x in batch
        ]
        ledger = costs(extra, name, "h16review")
        times = sorted(float(x["elapsed_s"]) for x in extra if int(x["input"]))
        ledger.update(
            calls=len(times),
            median_s=f"{median(times):.4f}" if times else "",
            p95_s=f"{times[ceil(0.95 * len(times)) - 1]:.4f}" if times else "",
        )
        usage.append(ledger)
        for key, table in (
            ("decision", coverage),
            ("issue", checks),
            ("route", routes),
            ("strategy", strategies),
        ):
            for tag in sorted({r[key] for r in group}):
                subset = [r for r in group if r[key] == tag]
                eligible = [r for r in subset if int(r["answerable"])]
                unsupported = [r for r in subset if not int(r["answerable"])]
                g, lost = changes(eligible, "h10", "h16")
                rg, rl = changes(unsupported, "h14", "h16", {"correct_abstention"})
                vs14 = changes(eligible, "h14", "h16")
                table.append(
                    dict(
                        dataset=name,
                        **{key: tag},
                        total=len(subset),
                        gains_vs_h14=vs14[0],
                        losses_vs_h14=vs14[1],
                        n=len(eligible),
                        changed=sum(r["decision"] in CHANGES for r in subset),
                        gains_vs_h10=g,
                        losses_vs_h10=lost,
                        refusal_gains=rg,
                        refusal_losses=rl,
                        status_changes=sum(r["h14"] != r["h16"] for r in subset),
                    )
                )
    adjusted = holm(tests)
    for c in comparisons:
        name = c["dataset"]
        primary = c["control"] == "h14"
        c.update(
            p=f"{tests[name]:.8g}" if primary else "",
            p_holm=f"{adjusted[name]:.8g}" if primary else "",
        )
    overall = []
    for arm in sorted({m["arm"] for m in metrics}):
        group = [m for m in metrics if m["arm"] == arm]
        if len(group) != len(old.EXPECTED):
            continue
        a = [r for r in data if int(r["answerable"])]
        u = [r for r in data if not int(r["answerable"])]
        wins, losses = changes(a, arm, "h16")
        rw, rl = changes(u, arm, "h16", {"correct_abstention"})
        accepted = sum(r[arm] in old.HITS for r in a)
        if accepted != sum(int(m["accepted"]) for m in group):
            raise ValueError("Aggregate drift")
        overall.append(
            dict(
                arm=arm,
                n=len(a),
                accepted=accepted,
                ex=f"{100 * accepted / len(a):.4f}",
                cm=f"{100 * mean(float(r[arm + '_cm']) for r in a):.4f}"
                if all(r[arm + "_cm"] for r in a)
                else "",
                unanswerable=len(u),
                refused=sum(r[arm] == "correct_abstention" for r in u),
                h16_gains=wins,
                h16_losses=losses,
                h16_refusal_gains=rw,
                h16_refusal_losses=rl,
            )
        )
    overall.sort(key=lambda row: -row["accepted"])
    return (
        metrics,
        comparisons,
        usage,
        coverage,
        checks,
        routes,
        strategies,
        drafts,
        overall,
    )


def verify():
    info = json.loads((STUDY / "receipts.json").read_text())
    if (
        info["config"]["previous"]
        != sha256((prior.STUDY / "receipts.json").read_bytes()).hexdigest()
        or info["config"]["protocol"] != info["hashes"]["protocol.md"]
        or info["config"]["model"] != "gpt-6-luna"
    ):
        raise ValueError("Changed study")
    for f in (*FILES, "protocol.md", "paired.csv"):
        if sha256((STUDY / f).read_bytes()).hexdigest() != info["hashes"][f]:
            raise ValueError("Changed file")
    result = summarize(rows(STUDY / "paired.csv"))
    for f, t in zip(FILES, result, strict=True):
        if csv_bytes(t) != (STUDY / f).read_bytes():
            raise ValueError("Table drift")
    return result


def export(out):
    from . import h10, h16, h16_score
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h16.load(out)
    cfg = h16_score.manifest(out)
    if read(out / "scoring.json") != cfg:
        raise ValueError("Scorer drift")
    manifests = {}
    ids = []
    for arm in ("h16draft", "h16"):
        h10.validate(out, arm)
        manifests[arm] = digest(out / (arm + ".json"))
        for n, i in h16.schedule():
            rec = read(h10.path(out, n, i, arm))
            if arm == "h16draft" or rec["route"] in ACTIVE:
                ids.append(rec["response_id"])
            elif rec.get("response_id"):
                raise ValueError("Unexpected review")
    if not all(ids) or len(set(ids)) != len(ids):
        raise ValueError("Repeated response")
    expected = [
        h16_score.measure(out, n, i, s)
        for n, batch in jobs.items()
        for i, s in enumerate(batch)
    ]
    if csv_bytes(expected) != (out / "paired.csv").read_bytes():
        raise ValueError("Outcome drift")
    paired = rows(out / "paired.csv")
    result = summarize(paired)
    dest = out / "results"
    dest.mkdir(exist_ok=True)
    for f, t in zip(("paired.csv", *FILES), (paired, *result), strict=True):
        (dest / f).write_bytes(csv_bytes(t))
    hashes = {f: digest(dest / f) for f in ("paired.csv", *FILES)}
    freeze(
        dest / "receipts.json",
        dict(
            config=read(out / "config.json"),
            scoring=cfg,
            manifests=manifests,
            hashes=hashes | {"protocol.md": digest(STUDY / "protocol.md")},
        ),
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    for table in export(args.export) if args.export else verify():
        print(csv_bytes(table).decode())
