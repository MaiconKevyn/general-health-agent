"""Rebuild H.11 paired estimates with only the standard library."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from . import h10_tables as prior
from .h2_tables import changes
from .h456_tables import usage as costs
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes

STUDY = prior.STUDY.parent / "2026-12-21-h11"
FILES = ("metrics.csv", "contrasts.csv", "usage.csv", "decisions.csv", "issues.csv")
CHANGES = {"repaired", "recovered", "abstained"}
PRESERVED = {"kept", "invalid", "unbound", "unsafe", "uncited", "unchanged"}
ISSUES = {"none", "time", "role", "output", "filter", "join", "answerability", "grain"}
old = prior.old


def combine(results):
    data = prior.combine(rows(prior.STUDY / "paired.csv"))
    for r, x in zip(data, results, strict=True):
        if (r["dataset"], r["pair"]) != (x["dataset"], x["pair"]):
            raise ValueError("Misaligned H.11 pair")
        decision = x["decision"]
        if (
            decision not in CHANGES | PRESERVED
            or x["issue"] not in ISSUES
            or x["source"] not in {"question", "documented", "confirmed", "none"}
            or (decision in CHANGES and "none" in (x["issue"], x["source"]))
        ):
            raise ValueError("Invalid review")
        refused = {"missed", "abstained", "correct_abstention"}
        if decision in CHANGES and (r["h10"] in refused, x["status"] in refused) != (
            decision == "recovered",
            decision == "abstained",
        ):
            raise ValueError("Inconsistent transition")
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
            h11=x["status"],
            h11_cm=x["cm"],
            decision=decision,
            issue=x["issue"],
            source=x["source"],
        )
    return data


def summarize(results):
    metrics = list(prior.verify()[0])
    data = combine(results)
    comparisons, usage, coverage, checks = [], [], [], []
    tests = {}
    for name, n in old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        batch = [r for r in results if r["dataset"] == name]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(group) != 100 or len(a) != n:
            raise ValueError("Wrong denominator")
        statuses = Counter(r["h11"] for r in a)
        accepted = sum(statuses[k] for k in old.HITS)
        executed = sum(statuses[k] for k in old.EXECUTED)
        missed = sum(statuses[k] for k in old.MISSES)
        refused = sum(r["h11"] == "correct_abstention" for r in u)
        invalid = sum(r["h11"] == "invalid" for r in u)
        for ctrl in [m["arm"] for m in metrics if m["dataset"] == name]:
            g, lost = changes(a, ctrl, "h11")
            rg, rl = changes(u, ctrl, "h11", {"correct_abstention"})
            comparisons.append(
                dict(
                    dataset=name,
                    arm="h11",
                    control=ctrl,
                    n=n,
                    gains=g,
                    losses=lost,
                    delta_pp=f"{100 * (g - lost) / n:.4f}",
                    refusal_gains=rg,
                    refusal_losses=rl,
                )
            )
            if ctrl == "h10":
                tests[name] = mcnemar(g, lost)
        metrics.append(
            dict(
                dataset=name,
                arm="h11",
                n=n,
                accepted=accepted,
                ex=f"{100 * accepted / n:.4f}",
                cm=f"{100 * mean(float(r['h11_cm']) for r in a):.4f}",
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
        usage.append(costs(batch, name, "h11"))
        for key, table in (("decision", coverage), ("issue", checks)):
            for tag in sorted({r[key] for r in group}):
                subset = [r for r in group if r[key] == tag]
                eligible = [r for r in subset if int(r["answerable"])]
                unsupported = [r for r in subset if not int(r["answerable"])]
                g, lost = changes(eligible, "h10", "h11")
                rg, rl = changes(unsupported, "h10", "h11", {"correct_abstention"})
                table.append(
                    dict(
                        dataset=name,
                        **{key: tag},
                        total=len(subset),
                        n=len(eligible),
                        changed=sum(r["decision"] in CHANGES for r in subset),
                        gains=g,
                        losses=lost,
                        refusal_gains=rg,
                        refusal_losses=rl,
                        status_changes=sum(r["h10"] != r["h11"] for r in subset),
                    )
                )
    adjusted = holm(tests)
    for c in comparisons:
        name = c["dataset"]
        primary = c["control"] == "h10"
        c.update(
            p=f"{tests[name]:.8g}" if primary else "",
            p_holm=f"{adjusted[name]:.8g}" if primary else "",
        )
    return metrics, comparisons, usage, coverage, checks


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
    from . import h10, h11, h11_score
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h11.load(out)
    cfg = h11_score.manifest(out)
    if read(out / "scoring.json") != cfg:
        raise ValueError("Scorer drift")
    h10.validate(out, "h11")
    manifests = {"h11": digest(out / "h11.json")}
    ids = {read(h10.path(out, n, i, "h11"))["response_id"] for n, i in h11.schedule()}
    if len(ids) != 600:
        raise ValueError("Repeated response")
    expected = [
        h11_score.measure(out, n, i, s)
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
