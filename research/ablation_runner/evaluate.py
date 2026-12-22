"""Offline paired scoring. Read only completed predictions and frozen references."""

from collections import Counter, defaultdict
from contextlib import nullcontext
import json
import os
from time import monotonic

from healthbench.cm import component_match
from healthbench.run import read
from research import (
    ablation_plan as plan,
    sample_local,
    sample_sets,
    sihrd9_score,
    transfer,
)
from research.discovery_score import connection
from .protocol import R1, case_key
from .store import fingerprint


def references(name, args):
    cases, _ = sample_sets.population(name, args.source)
    if name == plan.SIH:
        gold = json.loads(
            (args.source / "eval/gold_v32.json").read_text(),
            object_hook=sihrd9_score.decode,
        )["cases"]
        return [(c, gold[c["id"]]["rows"]) for c in cases]
    folder = "transfer" if name in transfer.SIZES else name
    audit = {
        row["key"]: row for row in read(args.inventory.parent / folder / "audit.json")
    }
    return [(c, audit[c.key]) for c in cases]


def assess(case, ref, pred, db=None, judge=None):
    start = monotonic()
    sql = pred["sql"]
    if db is not None:
        outcome = sihrd9_score.evaluate(
            db, judge, case, ref, sql, pred["invalid"], series=True
        )
        status = outcome["status"]
        hit = status in sihrd9_score.ACCEPTED
        cm = outcome["cm"]
        answerable = True
    else:
        status = sample_local.evaluate(
            case, dict(pred, usage={}, elapsed_s=0, model=None, tier=None), ref
        )
        cm = component_match(case.gold, sql)
        answerable = case.gold is not None
        hit = status == "correct_sql"
    return dict(
        answerable=answerable,
        status=status,
        correct=hit or status == "correct_abstention",
        cm=cm,
        attempt=bool(sql) and not pred["invalid"],
        elapsed_s=monotonic() - start,
    )


def score(log, args, design=R1):
    config = log.config
    if not log.get("complete", "generation", log.identity):
        raise ValueError("Resume generation before scoring")
    for name, positions in config["positions"].items():
        refs = references(name, args)
        duck = name == plan.SIH
        judge = sihrd9_score.evaluator(args.source) if duck else None
        with connection(args.db, log.folder) if duck else nullcontext() as db:
            if duck:
                sihrd9_score.resources(db)
            for i in positions:
                case, ref = refs[i]
                for arm in config["arms"]:
                    if design.unavailable(name, arm):
                        continue
                    key = case_key(name, i, arm)
                    pred = log.get("prediction", key)
                    context = [log.identity, pred]
                    if log.get("score", key, context) is None:
                        log.put(
                            "score",
                            key,
                            context,
                            assess(case, ref, pred["final"], db, judge),
                        )
        print(name, len(positions), "items scored", flush=True)
    if log.count("score") != config["expected"]["predictions"]:
        raise ValueError("Incomplete scores")
    log.seal("scoring", ("score",))
    log.once("complete", "scoring", log.identity, lambda: True)


def calls(log):
    totals = defaultdict(Counter)
    for (key,) in log.db.execute("SELECT key FROM events WHERE kind='call'"):
        record = log.get("call", key)
        name, _, arm, _ = (
            key.split("/")
            if not key.startswith("catalog/")
            else (key.split("/")[1], "", "catalog", "")
        )
        group = totals[name, arm.removesuffix("_draft")]
        if "reused_from" in record:
            group["reused"] += 1
            continue
        group["calls"] += 1
        group["seconds"] += record["elapsed_s"]
        group["prompt"] += record["usage"].get("prompt_tokens", 0)
        group["completion"] += record["usage"].get("completion_tokens", 0)
        if record["usd"] is None:
            group["unpriced"] += 1
        else:
            group["estimated_usd"] += record["usd"]
    return totals


def summary(items, controls):
    answerable = sum(r["answerable"] for r in items)
    refused = sum(r["status"] == "correct_abstention" for r in items)
    correct = sum(r["correct"] and r["answerable"] for r in items)
    paired = {}
    if controls:
        pairs = list(zip(controls, items, strict=True))
        for flag, label in ((True, "ex"), (False, "refusal")):
            selected = [
                (a["correct"], b["correct"])
                for a, b in pairs
                if b["answerable"] == flag
            ]
            paired[label] = dict(
                gains=selected.count((False, True)),
                losses=selected.count((True, False)),
            )
    return dict(
        n=len(items),
        answerable=answerable,
        correct_sql=correct,
        correct_abstention=refused,
        ex_pct=100 * correct / answerable if answerable else None,
        refusal_pct=100 * refused / (len(items) - answerable)
        if len(items) > answerable
        else None,
        cm_pct=100 * sum(r["cm"] for r in items if r["answerable"]) / answerable
        if answerable
        else None,
        attempts=sum(r["attempt"] for r in items),
        statuses=dict(Counter(r["status"] for r in items)),
        paired=paired,
    )


def report(log, design=R1):
    if not log.get("complete", "scoring", log.identity):
        raise ValueError("Incomplete scoring")
    log.check_seal("scoring")
    config = log.config
    usage = calls(log)
    results = []
    for row in design.verify():
        name = row["dataset"]
        arm = row["version"].split("@")[0]
        if name not in config["positions"] or arm not in config["arms"]:
            continue
        cell = dict(
            dataset=name,
            variant=row["version"],
            control=row["control"],
            reuse=row["reuse"],
        )
        if "rq" in row:
            cell.update(rq=row["rq"], role=row["role"])
        if design.unavailable(name, arm):
            results.append(dict(cell, unavailable=design.unavailable(name, arm)))
            continue

        def load(a, name=name):
            return [
                log.get("score", case_key(name, i, a))
                for i in config["positions"][name]
            ]

        control = row["control"]
        items = load(arm)
        controls = load(control) if control in config["arms"] else []
        metrics = summary(items, controls)
        if config["scope"] == "full":
            seen = set(config["development"][name])
            for label, flag in (("development", True), ("other", False)):
                idx = [
                    j
                    for j, i in enumerate(config["positions"][name])
                    if (i in seen) == flag
                ]
                metrics[label] = summary(
                    [items[j] for j in idx],
                    [controls[j] for j in idx] if controls else [],
                )
        cumulative = Counter(usage[name, arm])
        ancestor = arm
        while ancestor in design.reuse:
            ancestor = design.reuse[ancestor].split(".")[0]
            cumulative.update(usage[name, ancestor])
        results.append(
            dict(
                cell,
                **metrics,
                incremental=usage[name, arm],
                with_parents=cumulative,
                repetition=plan.condition(arm, name).startswith("repetição"),
            )
        )
    body = dict(
        model=config["model"],
        simulation=config["model"] == "simulation",
        protocol=log.identity,
        scope=config["scope"],
        rep=config["rep"],
        preparation={n: usage[n, "catalog"] for n in config["positions"]},
        total_calls=sum(g["calls"] for g in usage.values()),
        reused=sum(g["reused"] for g in usage.values()),
        attempts=log.count("attempt"),
        cells=results,
    )
    if hasattr(design, "contrasts"):
        body["contrasts"] = design.contrasts(log)
    dest = log.folder / "summary.json"
    if dest.exists() and read(dest) != body:
        raise ValueError("Report drift")
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(body, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    )
    os.replace(tmp, dest)
    print("Summary", dest, "SHA", fingerprint(body))
