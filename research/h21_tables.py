"""Public H.21 paired audit. Private exports read only sealed local and generation journals."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from statistics import mean, median

from . import h19_tables as history, h20_tables as prev
from .tables import csv_bytes

STUDY = prev.STUDY.parent / "h21"
BASE = "h14_nodoc"
rows = history.rows
GROUPS = prev.prior.GROUPS
ROUTES = (
    "base_abstention",
    "other_abstention",
    "identical",
    "unparsed",
    "base_error",
    "other_error",
    "equal",
    "unclassified",
    "review",
)
ISSUES = {"source", "join", "filter", "aggregation", "projection", "ranking", "set"}
DECISIONS = ("skipped", "tie", "retained", "switched", "uncited", "invalid")


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def versions():
    return dict(
        plan=stamp(STUDY / "protocol.md"),
        previous=stamp(prev.STUDY / "receipts.json"),
        history=stamp(history.STUDY / "receipts.json"),
        preparation=stamp(history.STUDY.parent / "2026-12-21-h78/preparation.csv"),
        **{
            name: stamp(Path(__file__).with_name(name + ".py"))
            for name in ("h21", "h21_local", "h21_prepare", "h21_sample", "parallel_r1")
        },
    )


def baseline():
    data = history.combine(rows(history.STUDY / "paired.csv"))
    nodoc = prev.base()
    h20 = rows(prev.STUDY / "paired.csv")
    for r, x, y in zip(data, nodoc, h20, strict=True):
        if any(
            (r["dataset"], r["pair"]) != (z["dataset"], z["pair"]) for z in (x, y)
        ) or any(r[k] != x[k] for k in ("d1", "h14", "answerable")):
            raise ValueError("Historical pair drift")
        for arm in prev.prior.ARMS:
            r[arm], r[arm + "_cm"] = x[arm], x[arm + "_cm"]
        r.update(h20=y["status"], h20_cm=y["cm"])
    return data


def validate(r, trace):
    if (r["dataset"], r["pair"]) != (trace["dataset"], trace["pair"]):
        raise ValueError("Wrong sample order")
    route = trace["route"]
    decision = trace["decision"]
    vote = trace["choice"]
    selected = trace["selected"]
    if (
        route not in ROUTES
        or decision not in DECISIONS
        or (route == "review") != (decision != "skipped")
        or selected != ("d1" if decision == "switched" else BASE)
        or trace["a"] not in ("d1", BASE)
    ):
        raise ValueError("Invalid route or selection")
    if decision in ("retained", "switched"):
        if (
            vote not in ("A", "B")
            or (vote == "A") != (selected == trace["a"])
            or trace["issue"] not in ISSUES
        ):
            raise ValueError("Vote drift")
    elif vote != "none" or trace["issue"] != "none":
        raise ValueError("Invalid fallback")
    if (trace["status"], trace["cm"]) != (r[selected], r[selected + "_cm"]):
        raise ValueError("Outcome not inherited")
    r.update(h21=trace["status"], h21_cm=trace["cm"], trace=trace)


def metric(name, arm, a, u):
    s = Counter(r[arm] for r in a)
    accepted = sum(s[k] for k in history.old.HITS)
    executed = sum(s[k] for k in history.old.EXECUTED)
    missed = sum(s[k] for k in history.old.MISSES)
    refused = sum(r[arm] == "correct_abstention" for r in u)
    invalid = sum(r[arm] == "invalid" for r in u)
    cms = [r.get(arm + "_cm", "") for r in a]
    return dict(
        dataset=name,
        arm=arm,
        n=len(a),
        accepted=accepted,
        ex=f"{100 * accepted / len(a):.4f}",
        cm=f"{100 * mean(map(float, cms)):.4f}" if all(cms) else "",
        strict=s["exato"] if name == "sihrd9" else "",
        executed=executed,
        missed=missed,
        failures=len(a) - executed - missed,
        unanswerable=len(u),
        refused=refused,
        attempts=len(u) - refused - invalid,
        invalid_u=invalid,
    )


def summarize(pairs):
    data = baseline()
    for r, t in zip(data, pairs, strict=True):
        validate(r, t)
    available = {(r["dataset"], r["arm"]) for r in rows(history.STUDY / "metrics.csv")}
    metrics, contrasts, coverage, issues = [], [], [], []
    for name, names in GROUPS.items():
        group = [r for r in data if r["dataset"] in names]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        arms = sorted(
            {arm for _, arm in available if all((n, arm) in available for n in names)}
        )
        for arm in (*arms, *prev.prior.ARMS, "h20", "h21"):
            metrics.append(metric(name, arm, a, u))
            if arm != "h21":
                contrasts.append(prev.prior.contrast(name, a, u, "h21", arm))
        switched = [r for r in a if r["trace"]["decision"] == "switched"]
        for issue in sorted(ISSUES):
            part = [r for r in switched if r["trace"]["issue"] == issue]
            if part:
                gains, losses = history.changes(part, BASE, "h21")
                issues.append(
                    dict(
                        dataset=name,
                        issue=issue,
                        switched=len(part),
                        gains=gains,
                        losses=losses,
                        stable=len(part) - gains - losses,
                    )
                )
        routes = Counter(r["trace"]["route"] for r in group)
        decisions = Counter(r["trace"]["decision"] for r in group)
        checks = [r for r in a if r["trace"]["route"] == "review"]
        win, loss = history.changes(checks, BASE, "d1")
        coverage.append(
            dict(
                dataset=name,
                n=len(group),
                **{k: routes[k] for k in ROUTES},
                **{k: decisions[k] for k in DECISIONS if k != "skipped"},
                review_a=len(checks),
                opportunities=win,
                risks=loss,
                base_first=sum(
                    r["trace"]["a"] == BASE
                    for r in group
                    if r["trace"]["route"] == "review"
                ),
                chose_a=sum(r["trace"]["choice"] == "A" for r in group),
                chose_b=sum(r["trace"]["choice"] == "B" for r in group),
            )
        )
    if not issues:
        issues.append(
            dict(dataset="total", issue="none", switched=0, gains=0, losses=0, stable=0)
        )
    return {
        "metrics.csv": metrics,
        "contrasts.csv": contrasts,
        "coverage.csv": coverage,
        "issues.csv": issues,
    }


def estimate_d1(args, order):
    from healthbench.prepare import ROOT
    from healthbench.run import read
    from healthbench.score import estimate_usd
    from . import sample_sets, transfer, h456_controls, discovery

    h456_controls.check_predictions()
    discovery.control(args.base)
    costs = Counter()
    for name, positions in order.items():
        cases, indices = sample_sets.load(name, args.source)
        if positions != indices:
            raise ValueError("Sample order drift")
        for i, c in zip(positions, cases, strict=True):
            if name == "sihrd9":
                path = args.base / "predictions" / f"{i}.json"
            else:
                folder = (
                    "d1-transfer-2026-12-19/validated"
                    if name in transfer.SIZES
                    else "baseline-d1/predictions"
                )
                path = ROOT / "runs" / folder / f"{c.key}.json"
            costs[name] += estimate_usd(read(path))
    return costs


def preparation(name):
    return sum(
        float(r["usd"])
        for r in rows(history.STUDY.parent / "2026-12-21-h78/preparation.csv")
        if r["dataset"] == name
    )


def chain(name):
    if name in prev.prior.EHR:
        items = [
            r
            for arm in ("h10", "h14")
            for r in rows(history.STUDY.parent / ("2026-12-21-" + arm) / "usage.csv")
            if r["dataset"] == name
        ]
    else:
        items = [
            r
            for r in rows(prev.prior.STUDY / "usage.csv")
            if r["dataset"] == name and r["arm"].endswith("_nodoc")
        ]
    if len(items) != 2:
        raise ValueError("Missing usage")
    return sum(int(r["calls"]) for r in items), sum(float(r["usd"]) for r in items)


def export(args):
    from . import h21_sample
    from .ablation_runner import protocol, store, evaluate

    settings, stages = h21_sample.load(args.local, "gpt-6-luna")
    costs = estimate_d1(args, settings["sample_order"])
    pairs = []
    with store.journal(args.export) as log:
        if log.config != settings or log.count("prediction") != 600:
            raise ValueError("Expected full measured sample")
        log.check_seal("generation")
        times = Counter()
        durations = []
        ids = set()
        for r in baseline():
            n = r["dataset"]
            i = settings["sample_order"][n][int(r["pair"]) - 1]
            key = protocol.case_key(n, i, "h21")
            stage = stages[key]
            pair = stage["pair"]
            check = stage["check"]
            times[n] += stage["seconds"]
            pred = log.get("prediction", key, [log.identity, stage])
            call = log.get("call", key + "/0")
            if bool(call) != (check["route"] == "review"):
                raise ValueError("Unexpected request")
            if call:
                if (
                    not call["id"]
                    or call["model"] != settings["model"]
                    or call["tier"] not in ("default", "standard")
                ):
                    raise ValueError("Unexpected provider")
                ids.add(call["id"])
                durations.append(call["elapsed_s"])
            selected = "d1" if pred["changed"] else BASE
            if pred["sql"] != pair["other" if pred["changed"] else "base"]:
                raise ValueError("Selected SQL changed")
            pairs.append(
                dict(
                    dataset=n,
                    pair=r["pair"],
                    route=check["route"],
                    a="d1" if pair["reverse"] else BASE,
                    choice=pred["choice"],
                    decision=pred["decision"],
                    issue=pred["issue"],
                    selected=selected,
                    status=r[selected],
                    cm=r[selected + "_cm"],
                )
            )
        if (
            not len(ids)
            == log.count("attempt")
            == log.count("call")
            == settings["max_calls"]
        ):
            raise ValueError("Missing calls")
        usage = evaluate.calls(log)
        ledger = []
        for n in sorted(times):
            v = usage[n, "h21"]
            if v["unpriced"] or v["reused"]:
                raise ValueError("Unpriced or reused selector")
            calls, usd = chain(n)
            ledger.append(
                dict(
                    dataset=n,
                    calls=v["calls"],
                    prompt=v["prompt"],
                    completion=v["completion"],
                    local_seconds=f"{times[n]:.4f}",
                    api_seconds=f"{v['seconds']:.4f}",
                    usd=f"{v['estimated_usd']:.9f}",
                    preparation_usd=f"{preparation(n):.9f}",
                    base_calls=calls,
                    base_usd=f"{usd:.9f}",
                    d1_usd=f"{costs[n]:.9f}",
                )
            )
        files = {"paired.csv": pairs, "usage.csv": ledger, **summarize(pairs)}
        rec = dict(
            model=settings["model"],
            protocol=settings["protocol"],
            calls=len(ids),
            workers=settings["workers"],
            selector_median_s=round(median(durations), 4),
            selector_p95_s=round(sorted(durations)[ceil(0.95 * len(durations)) - 1], 4),
            local=settings["local"],
            local_seal=settings["seal"],
            journal=log.identity,
            generation=log.get("seal", "generation")["digest"],
            sources=versions(),
            sha256={k: sha256(csv_bytes(v)).hexdigest() for k, v in files.items()},
        )
        folder = args.export / "results"
        folder.mkdir(exist_ok=True)
        for k, v in files.items():
            (folder / k).write_bytes(csv_bytes(v))
        (folder / "receipts.json").write_text(
            json.dumps(rec, indent=2, sort_keys=True) + "\n"
        )
        return folder


def verify(folder=STUDY):
    history.verify()
    prev.verify()
    rec = json.loads((folder / "receipts.json").read_text())
    if (
        rec["model"] != "gpt-6-luna"
        or rec["protocol"] != "h21-v1"
        or rec["sources"] != versions()
    ):
        raise ValueError("Changed H.21 inputs")
    tables = summarize(rows(folder / "paired.csv"))
    for f in ("paired.csv", "usage.csv", *tables):
        if stamp(folder / f) != rec["sha256"][f] or (
            f in tables and csv_bytes(tables[f]) != (folder / f).read_bytes()
        ):
            raise ValueError("Changed table " + f)
    usage = rows(folder / "usage.csv")
    counts = {
        r["dataset"]: r["review"]
        for r in tables["coverage.csv"]
        if len(GROUPS[r["dataset"]]) == 1
    }
    if (
        len(usage) != 6
        or sum(counts.values()) != rec["calls"]
        or counts != {r["dataset"]: int(r["calls"]) for r in usage}
    ):
        raise ValueError("Incomplete usage")
    for r in usage:
        calls, usd = chain(r["dataset"])
        if (
            abs(float(r["preparation_usd"]) - preparation(r["dataset"])) > 1e-8
            or int(r["base_calls"]) != calls
            or abs(usd - float(r["base_usd"])) > 1e-8
        ):
            raise ValueError("Changed historical cost")
    print(
        "H.21 verified",
        rec["calls"],
        "selector calls, estimated USD",
        sum(float(r["usd"]) for r in usage),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for label in ("export", "local", "source", "base"):
        parser.add_argument("--" + label, type=Path)
    args = parser.parse_args()
    verify(export(args) if args.export else STUDY)
