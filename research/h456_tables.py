"""Rebuild all paired H.4–H.6 contrasts using only non-textual outcomes."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean, median

from . import h3_tables as last, h2_tables as prior, h1_tables as old
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes
from .variability_tables import cost

STUDY = last.STUDY.parent / "2026-12-21-h456"
ARMS = ("h4", "h5", "h6")
FILES = ("metrics.csv", "contrasts.csv", "usage.csv", "routes.csv")
CHECKS = {
    "matched",
    "none",
    "abstained",
    "unchecked",
    "ambiguous",
    "unsupported",
    "inconsistent",
    "missing",
    "invalid",
    "mismatch",
    "off",
}


def combine(controls, results):
    last.verify()
    history = last.combine(rows(last.STUDY / "paired.csv"))
    paired = []
    if len(results) != 1800 or len(controls) != 600:
        raise ValueError("Incomplete cohort")
    for j, (base, previous) in enumerate(zip(controls, history, strict=True)):
        for key in ("dataset", "pair", "answerable"):
            if base[key] != previous[key]:
                raise ValueError("Control sample mismatch")
        row = dict(base)
        if base["dataset"] == "sihrd9":
            if base["f3"] != previous["f3"] or base["f6_cm"] != previous["base_cm"]:
                raise ValueError("Control drift")
        else:
            row.update(f3=previous["base"], f3_cm=previous["base_cm"])
        for k in ("h1", "h2", "draft", "h3"):
            row[k] = previous[k]
            row[k + "_cm"] = previous[k + "_cm"]
        for arm, r in zip(ARMS, results[3 * j : 3 * j + 3], strict=True):
            if r["arm"] != arm or any(r[k] != base[k] for k in ("dataset", "pair")):
                raise ValueError("Misaligned treatment")
            if (
                r["check"] not in CHECKS
                or r["route"]
                not in {
                    "h4": {"profile"},
                    "h5": {"no_time", "no_competition", "no_schema", "competing"},
                    "h6": {"projection"},
                }[arm]
            ):
                raise ValueError("Unexpected check or route")
            if r["check"] != "invalid" and (r["check"] == "off") != (
                r["route"] not in ("competing", "projection")
            ):
                raise ValueError("Inactive check mismatch")
            if r["check"] in {
                "mismatch",
                "missing",
                "unsupported",
                "inconsistent",
                "ambiguous",
                "abstained",
            } and r["status"] not in old.MISSES | {"correct_abstention"}:
                raise ValueError("Rejection was executed")
            if int(base["answerable"]):
                if not 0 <= float(r["cm"]) <= 1 or r["status"] in {
                    "correct_abstention",
                    "unanswerable_attempt",
                }:
                    raise ValueError("Invalid answerable outcome")
            elif r["cm"] != "" or r["status"] not in {
                "correct_abstention",
                "unanswerable_attempt",
                "sql_error",
                "invalid",
            }:
                raise ValueError("Invalid refusal outcome")
            row[arm] = r["status"]
            row[arm + "_cm"] = r["cm"]
            row[arm + "_route"] = r["route"]
            row[arm + "_check"] = r["check"]
        paired.append(row)
    return paired


def usage(group, name, arm):
    tokens = Counter()
    usd = Decimal(0)
    times = []
    for r in group:
        counts = {k: int(r[k]) for k in old.LEDGER}
        if (
            cost(counts) != Decimal(r["usd"])
            or min(counts.values()) < 0
            or float(r["elapsed_s"]) < 0
        ):
            raise ValueError("Consumption drift")
        tokens.update(counts)
        usd += cost(counts)
        times.append(float(r["elapsed_s"]))
    return dict(
        dataset=name,
        arm=arm,
        calls=len(times),
        **tokens,
        usd=f"{usd:.9f}",
        median_s=f"{median(times):.4f}",
        p95_s=f"{sorted(times)[94]:.4f}",
    )


def summarize(controls, results):
    data = combine(controls, results)
    metrics, contrasts, ledger, routes = [], [], [], []
    tests = {}
    for name, n in old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(group) != 100 or len(a) != n:
            raise ValueError("Invalid denominator")
        earlier = (
            "c3 d1 e1 e2 e3 e4 e5 f1 f2 f3 f4 f5 f6"
            if name == "sihrd9"
            else "a b b1 b2 c1 c2 c3"
            + (" c3r" if name in ("spider", "bird", "ehrsql") else "")
            + " d1 f3"
        ).split()
        arms = earlier + ["h1", "h2", "draft", "h3", *ARMS]
        for i, arm in enumerate(arms):
            hits = Counter(r[arm] for r in a)
            if "" in hits:
                raise ValueError("Missing outcome")
            accepted = sum(hits[k] for k in old.HITS)
            executed = sum(hits[k] for k in old.EXECUTED)
            missed = sum(hits[k] for k in old.MISSES)
            refused = sum(r[arm] == "correct_abstention" for r in u)
            invalid = sum(r[arm] == "invalid" for r in u)
            scores = [float(r[arm + "_cm"]) for r in a if r.get(arm + "_cm")]
            if len(scores) not in (0, n):
                raise ValueError("Partial CM")
            metrics.append(
                dict(
                    dataset=name,
                    arm=arm,
                    n=n,
                    accepted=accepted,
                    ex=f"{100 * accepted / n:.4f}",
                    cm=f"{100 * mean(scores):.4f}" if scores else "",
                    exact=hits["exato"] if name == "sihrd9" else "",
                    executed=executed,
                    missed=missed,
                    failures=n - executed - missed,
                    unanswerable=len(u),
                    refused=refused,
                    attempts=len(u) - refused - invalid,
                    invalid_u=invalid,
                )
            )
            if arm not in ARMS:
                continue
            ledger.append(
                usage(
                    [r for r in results if r["dataset"] == name and r["arm"] == arm],
                    name,
                    arm,
                )
            )
            for ctrl in arms[:i]:
                g, lost = prior.changes(a, ctrl, arm)
                rg, rl = prior.changes(u, ctrl, arm, {"correct_abstention"})
                contrasts.append(
                    dict(
                        dataset=name,
                        arm=arm,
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
                    tests[name, arm] = mcnemar(g, lost)
            for route in sorted({r[arm + "_route"] for r in group}):
                subset = [r for r in group if r[arm + "_route"] == route]
                eligible = [r for r in subset if int(r["answerable"])]
                g, lost = prior.changes(eligible, "d1", arm)
                checks = Counter(r[arm + "_check"] for r in subset)
                routes.append(
                    dict(
                        dataset=name,
                        arm=arm,
                        route=route,
                        total=len(subset),
                        n=len(eligible),
                        gains=g,
                        losses=lost,
                        **{k: checks[k] for k in sorted(CHECKS)},
                    )
                )
    adjusted = holm(tests)
    for r in contrasts:
        key = (r["dataset"], r["arm"])
        primary = r["control"] == "d1"
        r.update(
            p=f"{tests[key]:.8g}" if primary else "",
            p_holm=f"{adjusted[key]:.8g}" if primary else "",
        )
    return metrics, contrasts, ledger, routes


def verify():
    info = json.loads((STUDY / "receipts.json").read_text())
    if (
        info["config"]["previous"]
        != sha256((last.STUDY / "receipts.json").read_bytes()).hexdigest()
        or info["config"]["protocol"] != info["hashes"]["protocol.md"]
        or info["config"]["model"] != "gpt-6-luna"
    ):
        raise ValueError("Historical drift")
    for file in (*FILES, "protocol.md", "paired.csv", "controls.csv"):
        if sha256((STUDY / file).read_bytes()).hexdigest() != info["hashes"][file]:
            raise ValueError("Study drift")
    result = summarize(rows(STUDY / "controls.csv"), rows(STUDY / "paired.csv"))
    for file, table in zip(FILES, result, strict=True):
        if csv_bytes(table) != (STUDY / file).read_bytes():
            raise ValueError("Table drift")
    return result


def check_files(out, jobs, paired):
    """Reconcile each published row with the original private checkpoints."""
    from . import h1, h456, sihrd9_score
    from healthbench.run import read
    from healthbench.prepare import digest

    receipts = read(out / "responses.json")
    if len(receipts) != len(paired):
        raise ValueError("Missing receipts")
    for r in paired:
        name, i, arm = r["dataset"], int(r["pair"]) - 1, r["arm"]
        path = h1.prediction(out, name, i, arm)
        key = digest(path)
        pred = read(path)
        h456.verify(pred, i, arm, jobs[name][i])
        saved = read(path.parent / "scores" / path.name)
        outcome = saved["outcome"]
        if key != receipts[str(path.relative_to(out))] or key != saved["response"]:
            raise ValueError("Changed prediction")
        expected = dict(
            status=outcome["status"],
            route=pred["route"],
            check=pred["check"],
            cm="" if outcome["cm"] is None else f"{outcome['cm']:.12f}",
            **sihrd9_score.bill(pred),
        )
        if any(r[k] != str(v) for k, v in expected.items()):
            raise ValueError("Changed paired outcome")


def export(out):
    from . import h456, h456_controls
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h456.load(out)
    cfg = read(out / "scoring.json")
    if cfg["config"] != digest(out / "config.json") or any(
        digest(Path(__file__).with_name(k)) != v for k, v in cfg["modules"].items()
    ):
        raise ValueError("Config drift")
    dest = out / "results"
    dest.mkdir(exist_ok=True)
    controls = rows(out / "controls.csv")
    paired = rows(out / "paired.csv")
    result = summarize(controls, paired)
    check_files(out, jobs, paired)
    for file, table in zip(
        ("controls.csv", "paired.csv", *FILES), (controls, paired, *result), strict=True
    ):
        (dest / file).write_bytes(csv_bytes(table))
    hashes = {f: digest(dest / f) for f in ("controls.csv", "paired.csv", *FILES)}
    freeze(
        dest / "receipts.json",
        dict(
            config=read(out / "config.json"),
            controls=digest(Path(h456_controls.__file__)),
            scoring=cfg,
            responses=digest(out / "responses.json"),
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
