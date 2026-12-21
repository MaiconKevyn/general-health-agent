"""Rebuild H.9 paired estimates with only the standard library."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from . import h78_tables as prior
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes

STUDY = prior.STUDY.parent / "2026-12-21-h9"
FILES = ("metrics.csv", "contrasts.csv", "usage.csv", "coverage.csv", "probes.csv")
KINDS = ("grain", "dependency", "join", "order")
old = prior.last.old


def combine(results):
    data = prior.combine(rows(prior.STUDY / "paired.csv"))
    for r, x in zip(data, results, strict=True):
        if (r["dataset"], r["pair"]) != (x["dataset"], x["pair"]):
            raise ValueError("Misaligned H.9 pair")
        counts = {
            k: int(x[k])
            for k in ("requested", "rejected", "sparse", "failed", "facts", *KINDS)
        }
        if (
            min(counts.values()) < 0
            or counts["requested"] > 4
            or counts["requested"]
            != sum(counts[k] for k in ("rejected", "sparse", "failed", "facts"))
            or counts["facts"] != sum(counts[k] for k in KINDS)
            or float(x["local_s"]) < 0
            or int(x["invalid_plan"]) not in (0, 1)
            or (int(x["invalid_plan"]) and counts["requested"])
        ):
            raise ValueError("Inconsistent test counts")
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
        r.update(h9=x["status"], h9_cm=x["cm"], h9_count=counts["facts"])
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
        statuses = Counter(r["h9"] for r in a)
        accepted = sum(statuses[k] for k in old.HITS)
        executed = sum(statuses[k] for k in old.EXECUTED)
        missed = sum(statuses[k] for k in old.MISSES)
        refused = sum(r["h9"] == "correct_abstention" for r in u)
        invalid = sum(r["h9"] == "invalid" for r in u)
        for ctrl in [m["arm"] for m in metrics if m["dataset"] == name]:
            g, lost = prior.last.prior.changes(a, ctrl, "h9")
            rg, rl = prior.last.prior.changes(u, ctrl, "h9", {"correct_abstention"})
            comparisons.append(
                dict(
                    dataset=name,
                    arm="h9",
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
                arm="h9",
                n=n,
                accepted=accepted,
                ex=f"{100 * accepted / n:.4f}",
                cm=f"{100 * mean(float(r['h9_cm']) for r in a):.4f}",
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
        for phase in ("plan", "sql"):
            records = [
                {
                    k.removeprefix(phase + "_"): v
                    for k, v in r.items()
                    if k.startswith(phase + "_")
                }
                for r in batch
            ]
            usage.append(prior.last.usage(records, name, phase))
        for active in (True, False):
            subset = [r for r in group if bool(r["h9_count"]) == active]
            eligible = [r for r in subset if int(r["answerable"])]
            g, lost = prior.last.prior.changes(eligible, "d1", "h9")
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
        times = sorted(
            sum(float(x[k]) for k in ("local_s", "plan_elapsed_s", "sql_elapsed_s"))
            for x in batch
        )
        checks.append(
            dict(
                dataset=name,
                **{
                    k: sum(int(r[k]) for r in batch)
                    for k in (
                        "invalid_plan",
                        "requested",
                        "rejected",
                        "sparse",
                        "failed",
                        "facts",
                        *KINDS,
                    )
                },
                median_s=f"{median(times):.4f}",
                p95_s=f"{times[94]:.4f}",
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
    from . import h9, h9_score
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h9.load(out)
    cfg = h9_score.manifest(out)
    if read(out / "scoring.json") != cfg:
        raise ValueError("Scorer drift")
    manifests = {}
    ids = set()
    for arm in ("plan", "checks", "h9"):
        h9.validate(out, arm)
        manifests[arm] = digest(out / (arm + ".json"))
        if arm != "checks":
            for n, i in h9.schedule():
                ids.add(read(h9.path(out, n, i, arm))["response_id"])
    if len(ids) != 1200:
        raise ValueError("Repeated response")
    expected = [
        h9_score.measure(out, n, i, s)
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
