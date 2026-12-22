"""Rebuild H.14 paired estimates with only the standard library."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median
from math import ceil

from . import h13_tables as prior
from .h2_tables import changes
from .h456_tables import usage as costs
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes

STUDY = prior.STUDY.parent / "2026-12-21-h14"
FILES = (
    "metrics.csv",
    "contrasts.csv",
    "usage.csv",
    "decisions.csv",
    "issues.csv",
    "routes.csv",
    "relations.csv",
)
RELATIONS = (
    "fields",
    "not_after",
    "determines",
    "declared_lookup",
    "possible_lookup",
    "possible_label",
)
CHANGES = {"repaired"}
PRESERVED = prior.PRESERVED | {"protected", "restricted", "skipped"}
ISSUES = {"none", "time", "filter"}
ROUTES = {"calendar", "role", "order", "aligned", "unparsed", "abstention"}
old = prior.old


def combine(results):
    data = prior.combine(rows(prior.STUDY / "paired.csv"))
    for r, x in zip(data, results, strict=True):
        if (r["dataset"], r["pair"]) != (x["dataset"], x["pair"]):
            raise ValueError("Misaligned H.14 pair")
        decision = x["decision"]
        if (
            decision not in CHANGES | PRESERVED
            or x["issue"] not in ISSUES
            or x["source"] not in {"question", "documented", "confirmed", "none"}
            or (decision in CHANGES and "none" in (x["issue"], x["source"]))
        ):
            raise ValueError("Invalid review")
        skipped = decision == "skipped"
        if (
            x["route"] not in ROUTES
            or skipped != (x["route"] not in {"calendar", "role", "order"})
            or skipped
            and (
                x["issue"] != "none"
                or x["source"] != "none"
                or any(float(x[k]) for k in (*old.LEDGER, "elapsed_s", "usd"))
            )
            or not skipped
            and int(x["input"]) <= 0
        ):
            raise ValueError("Invalid activation")
        counts = [int(x[k]) for k in RELATIONS]
        if (
            min(counts) < 0
            or counts[0] > 8
            or sum(counts[1:]) > 10
            or (skipped and any(counts))
            or (x["route"] == "order" and not int(x["not_after"]))
        ):
            raise ValueError("Invalid relation profile")
        if x["route"] != r["route"] and (r["route"], x["route"]) != (
            "aligned",
            "order",
        ):
            raise ValueError("Changed prior route")
        refused = {"missed", "abstained", "correct_abstention"}
        if (r["h10"] in refused) != (x["route"] == "abstention") or (
            x["status"] in refused
        ) != (r["h10"] in refused):
            raise ValueError("Abstention changed")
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
        r.update(
            h14=x["status"],
            h14_cm=x["cm"],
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
    evidence = []
    tests = {}
    for name, n in old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        batch = [r for r in results if r["dataset"] == name]
        for key in RELATIONS:
            ns = [int(x[key]) for x in batch]
            evidence.append(
                dict(
                    dataset=name,
                    kind=key,
                    questions=sum(v > 0 for v in ns),
                    occurrences=sum(ns),
                )
            )
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(group) != 100 or len(a) != n:
            raise ValueError("Wrong denominator")
        statuses = Counter(r["h14"] for r in a)
        accepted = sum(statuses[k] for k in old.HITS)
        executed = sum(statuses[k] for k in old.EXECUTED)
        missed = sum(statuses[k] for k in old.MISSES)
        refused = sum(r["h14"] == "correct_abstention" for r in u)
        invalid = sum(r["h14"] == "invalid" for r in u)
        for ctrl in [m["arm"] for m in metrics if m["dataset"] == name]:
            g, lost = changes(a, ctrl, "h14")
            rg, rl = changes(u, ctrl, "h14", {"correct_abstention"})
            comparisons.append(
                dict(
                    dataset=name,
                    arm="h14",
                    control=ctrl,
                    n=n,
                    gains=g,
                    losses=lost,
                    delta_pp=f"{100 * (g - lost) / n:.4f}",
                    refusal_gains=rg,
                    refusal_losses=rl,
                )
            )
            if ctrl == "h13":
                tests[name] = mcnemar(g, lost)
        metrics.append(
            dict(
                dataset=name,
                arm="h14",
                n=n,
                accepted=accepted,
                ex=f"{100 * accepted / n:.4f}",
                cm=f"{100 * mean(float(r['h14_cm']) for r in a):.4f}",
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
        ledger = costs(batch, name, "h14")
        times = sorted(
            float(x["elapsed_s"]) for x in batch if x["decision"] != "skipped"
        )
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
        ):
            for tag in sorted({r[key] for r in group}):
                subset = [r for r in group if r[key] == tag]
                eligible = [r for r in subset if int(r["answerable"])]
                unsupported = [r for r in subset if not int(r["answerable"])]
                g, lost = changes(eligible, "h10", "h14")
                rg, rl = changes(unsupported, "h10", "h14", {"correct_abstention"})
                vs13 = changes(eligible, "h13", "h14")
                table.append(
                    dict(
                        dataset=name,
                        **{key: tag},
                        total=len(subset),
                        gains_vs_h13=vs13[0],
                        losses_vs_h13=vs13[1],
                        n=len(eligible),
                        changed=sum(r["decision"] in CHANGES for r in subset),
                        gains_vs_h10=g,
                        losses_vs_h10=lost,
                        refusal_gains=rg,
                        refusal_losses=rl,
                        status_changes=sum(r["h10"] != r["h14"] for r in subset),
                    )
                )
    adjusted = holm(tests)
    for c in comparisons:
        name = c["dataset"]
        primary = c["control"] == "h13"
        c.update(
            p=f"{tests[name]:.8g}" if primary else "",
            p_holm=f"{adjusted[name]:.8g}" if primary else "",
        )
    return metrics, comparisons, usage, coverage, checks, routes, evidence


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
    from . import h10, h14, h14_score
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h14.load(out)
    cfg = h14_score.manifest(out)
    if read(out / "scoring.json") != cfg:
        raise ValueError("Scorer drift")
    h10.validate(out, "h14")
    manifests = {"h14": digest(out / "h14.json")}
    ids = [
        read(h10.path(out, n, i, "h14")).get("response_id") for n, i in h14.schedule()
    ]
    called = [k for k in ids if k]
    planned = sum(
        v in h14.agent.ACTIVE
        for group in read(out / "routes.json").values()
        for v in group
    )
    if len(called) != len(set(called)) or len(called) != planned:
        raise ValueError("Repeated response")
    expected = [
        h14_score.measure(out, n, i, s)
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
