"""Rebuild H.10 paired estimates with only the standard library."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from . import h9_tables as prior
from .h2_tables import changes
from .h456_tables import usage as costs
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes

STUDY = prior.STUDY.parent / "2026-12-21-h10"
FILES = ("metrics.csv", "contrasts.csv", "usage.csv", "coverage.csv", "sources.csv")
KINDS = ("declared", "observed", "documented", "inferred")
old = prior.old


def combine(results):
    data = prior.combine(rows(prior.STUDY / "paired.csv"))
    for r, x in zip(data, results, strict=True):
        if (r["dataset"], r["pair"]) != (x["dataset"], x["pair"]):
            raise ValueError("Misaligned H.10 pair")
        counts = {k: int(x[k]) for k in KINDS}
        if not (
            0 <= counts["observed"] <= counts["declared"] <= 12
            and min(counts.values()) >= 0
            and counts["documented"] + counts["inferred"] == counts["declared"]
        ):
            raise ValueError("Inconsistent evidence")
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
        r.update(h10=x["status"], h10_cm=x["cm"], h10_count=counts["declared"])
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
        statuses = Counter(r["h10"] for r in a)
        accepted = sum(statuses[k] for k in old.HITS)
        executed = sum(statuses[k] for k in old.EXECUTED)
        missed = sum(statuses[k] for k in old.MISSES)
        refused = sum(r["h10"] == "correct_abstention" for r in u)
        invalid = sum(r["h10"] == "invalid" for r in u)
        for ctrl in [m["arm"] for m in metrics if m["dataset"] == name]:
            g, lost = changes(a, ctrl, "h10")
            rg, rl = changes(u, ctrl, "h10", {"correct_abstention"})
            comparisons.append(
                dict(
                    dataset=name,
                    arm="h10",
                    control=ctrl,
                    n=n,
                    gains=g,
                    losses=lost,
                    delta_pp=f"{100 * (g - lost) / n:.4f}",
                    refusal_gains=rg,
                    refusal_losses=rl,
                )
            )
            if ctrl == "d1":
                tests[name] = mcnemar(g, lost)
        metrics.append(
            dict(
                dataset=name,
                arm="h10",
                n=n,
                accepted=accepted,
                ex=f"{100 * accepted / n:.4f}",
                cm=f"{100 * mean(float(r['h10_cm']) for r in a):.4f}",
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
        usage.append(costs(batch, name, "h10"))
        for active in (True, False):
            subset = [r for r in group if bool(r["h10_count"]) == active]
            eligible = [r for r in subset if int(r["answerable"])]
            g, lost = changes(eligible, "d1", "h10")
            coverage.append(
                dict(
                    dataset=name,
                    active=int(active),
                    total=len(subset),
                    n=len(eligible),
                    gains=g,
                    losses=lost,
                )
            )
        for source in KINDS:
            counts = [int(x[source]) for x in batch]
            checks.append(
                dict(
                    dataset=name,
                    source=source,
                    questions=sum(bool(v) for v in counts),
                    entries=sum(counts),
                )
            )
    adjusted = holm(tests)
    for c in comparisons:
        name = c["dataset"]
        primary = c["control"] == "d1"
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
    from . import h10, h10_score
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h10.load(out)
    cfg = h10_score.manifest(out)
    if read(out / "scoring.json") != cfg:
        raise ValueError("Scorer drift")
    h10.validate(out, "h10")
    manifests = {"h10": digest(out / "h10.json")}
    ids = {read(h10.path(out, n, i, "h10"))["response_id"] for n, i in h10.schedule()}
    if len(ids) != 600:
        raise ValueError("Repeated response")
    expected = [
        h10_score.measure(out, n, i, s)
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
