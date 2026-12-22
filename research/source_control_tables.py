"""Reconstruct the six paired samples. Public verification uses the standard library."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from . import h14_tables as history
from .tables import csv_bytes

STUDY = history.STUDY.parent / "ablation/v2/luna-sample"
DOCS = ("sihrd9", "spider", "bird")
EHR = ("ehrsql", "eicu", "mimic_iii")
BASE = ("d1", "h10", "h14")
ARMS = ("h10_nodoc", "h14_nodoc", "h14_noind")
GROUPS = {
    **{n: (n,) for n in DOCS + EHR},
    "documented": DOCS,
    "ehr": EHR,
    "health": ("sihrd9", *EHR),
    "without_sihrd9": (*DOCS[1:], *EHR),
    "total": DOCS + EHR,
}
PAIRS = [(a, b) for a in ARMS for b in BASE] + [
    ("h14_nodoc", "h10_nodoc"),
    ("h14_nodoc", "h14_noind"),
]
REFUSAL = {"correct_abstention"}


def historical():
    history.verify()
    return history.combine(history.rows(history.STUDY / "paired.csv"))


def export(folder):
    from importlib.metadata import version
    from .ablation_runner import store, protocol, evaluate
    from . import source_controls, sample_sets
    from healthbench.run import read
    from healthbench.prepare import digest
    from .paper2 import Paper2

    runtime = Paper2.runtime()
    runtime["packages"].update({k: version(k) for k in ("duckdb", "PyYAML")})
    with store.journal(folder) as log:
        cfg = log.config
        if (
            cfg["model"] != "gpt-6-luna"
            or cfg["scope"] != "development"
            or cfg["protocol"] != Paper2.name
            or cfg["arms"] != list(ARMS)
            or cfg["runtime"] != runtime
            or cfg["study"]["runner"] != digest(Path(source_controls.__file__))
            or cfg["study"]["protocol"] != digest(STUDY / "protocol.md")
            or log.count("score") != 1200
            or log.count("prediction") != 1200
        ):
            raise ValueError("Unexpected study, environment or coverage")
        for stage in ("generation", "scoring"):
            log.check_seal(stage)
            if not log.get("complete", stage, log.identity):
                raise ValueError("Incomplete collection")
        for name in DOCS + EHR:
            if (
                sample_sets.stamp(cfg["sample_order"][name])
                != read(sample_sets.STUDY / "samples.json")[name]["sample_sha256"]
            ):
                raise ValueError("Sample order drift")
        rows = []
        for r in historical():
            name = r["dataset"]
            pos = cfg["sample_order"][name][int(r["pair"]) - 1]
            for arm in ARMS:
                if Paper2.unavailable(name, arm):
                    continue
                key = protocol.case_key(name, pos, arm)
                pred = log.get("prediction", key)
                result = log.get("score", key, [log.identity, pred])
                if result["answerable"] != bool(int(r["answerable"])):
                    raise ValueError("Changed denominator")
                if arm == "h14_nodoc":
                    draft = log.get(
                        "prediction", protocol.case_key(name, pos, "h10_nodoc")
                    )["raw"]
                elif arm == "h14_noind":
                    draft = log.get("stage", key + "/draft")
                else:
                    draft = None
                if pred["parent"] != (store.fingerprint(draft) if draft else None):
                    raise ValueError("Wrong draft")
                raw = pred["raw"]
                review = raw.get("review") or {}
                rows.append(
                    dict(
                        dataset=name,
                        pair=r["pair"],
                        arm=arm,
                        status=result["status"],
                        decision=raw.get("decision", ""),
                        proposed=int(
                            isinstance(review, dict) and bool(review.get("choice"))
                        ),
                        changed=int(
                            draft is not None and raw.get("sql") != draft.get("sql")
                        ),
                        cm=f"{result['cm']:.12f}" if result["answerable"] else "",
                    )
                )
        usage = evaluate.calls(log)
        ledger = []
        for (name, arm), u in sorted(usage.items()):
            if arm not in ARMS or u["unpriced"] or u["reused"]:
                raise ValueError("Unexpected usage")
            ledger.append(
                dict(
                    dataset=name,
                    arm=arm,
                    calls=u["calls"],
                    prompt=u["prompt"],
                    completion=u["completion"],
                    seconds=f"{u['seconds']:.3f}",
                    usd=f"{u['estimated_usd']:.9f}",
                )
            )
        ids = set()
        for (key,) in log.db.execute("SELECT key FROM events WHERE kind='call'"):
            rec = log.get("call", key)
            if (
                rec["model"] != cfg["model"]
                or not rec["id"]
                or rec["tier"] not in ("standard", "default")
            ):
                raise ValueError("Unexpected response")
            ids.add(rec["id"])
        if len(ids) != log.count("attempt") or len(ids) != sum(
            r["calls"] for r in ledger
        ):
            raise ValueError("Repeated or missing responses")
        files = {"paired.csv": rows, "usage.csv": ledger, **summarize(rows)}
        receipt = dict(
            model=cfg["model"],
            protocol=cfg["protocol"],
            rep=cfg["rep"],
            workers=cfg["study"]["workers"],
            runtime=cfg["runtime"],
            study=cfg["study"],
            journal=log.identity,
            attempts=len(ids),
            predictions=log.count("prediction"),
            seals={s: log.get("seal", s)["digest"] for s in ("generation", "scoring")},
            sha256={k: sha256(csv_bytes(v)).hexdigest() for k, v in files.items()},
        )
        dest = folder / "results"
        dest.mkdir(exist_ok=True)
        for k, v in files.items():
            (dest / k).write_bytes(csv_bytes(v))
        (dest / "receipts.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        )
        return dest


def merge(rows):
    data = historical()
    lookup = {(r["dataset"], r["pair"], r["arm"]): r for r in rows}
    if len(lookup) != len(rows) or len(rows) != 1200:
        raise ValueError("Invalid coverage")
    for r in data:
        for arm in ARMS:
            if arm.endswith("_nodoc") and r["dataset"] in EHR:
                original = arm.split("_")[0]
                r[arm], r[arm + "_cm"] = r[original], r[original + "_cm"]
                continue
            x = lookup.pop((r["dataset"], r["pair"], arm))
            if not x["status"] or (
                int(r["answerable"]) and not 0 <= float(x["cm"]) <= 1
            ):
                raise ValueError("Missing score or invalid CM")
            r[arm], r[arm + "_cm"] = x["status"], x["cm"]
    if lookup:
        raise ValueError("Unexpected pairs")
    return data


def contrast(name, a, u, arm, control):
    gains, losses = history.changes(a, control, arm)
    rg, rl = history.changes(u, control, arm, REFUSAL)
    return dict(
        dataset=name,
        arm=arm,
        control=control,
        n=len(a),
        gains=gains,
        losses=losses,
        delta_pp=f"{100 * (gains - losses) / len(a):.4f}",
        unanswerable=len(u),
        refusal_gains=rg,
        refusal_losses=rl,
    )


def summarize(rows):
    data = merge(rows)
    metrics, contrasts, rq = [], [], []
    questions = history.rows(STUDY.parent / "contrasts.csv")
    for name, names in GROUPS.items():
        group = [r for r in data if r["dataset"] in names]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        for arm in BASE + ARMS:
            s = Counter(r[arm] for r in a)
            hits = sum(s[k] for k in history.old.HITS)
            missed = sum(s[k] for k in history.old.MISSES)
            refused = sum(r[arm] in REFUSAL for r in u)
            invalid = sum(r[arm] == "invalid" for r in u)
            fresh = sum(
                arm in ARMS and (arm == "h14_noind" or r["dataset"] in DOCS)
                for r in group
            )
            metrics.append(
                dict(
                    dataset=name,
                    arm=arm,
                    new=fresh,
                    reused=len(group) - fresh,
                    n=len(a),
                    accepted=hits,
                    exact=s["exato"] if name == "sihrd9" else "",
                    ex=f"{100 * hits / len(a):.4f}",
                    cm=f"{100 * mean(float(r[arm + '_cm']) for r in a):.4f}",
                    missed=missed,
                    failures=len(a) - missed - sum(s[k] for k in history.old.EXECUTED),
                    unanswerable=len(u),
                    refused=refused,
                    attempts=len(u) - refused - invalid,
                    invalid_u=invalid,
                )
            )
        for arm, control in PAIRS:
            contrasts.append(contrast(name, a, u, arm, control))
        if name in DOCS + EHR:
            scope = "documented" if name in DOCS else "undocumented"
            for c in questions:
                arm, control = c["intervention"], c["control"]
                if c["scope"] in ("all", scope) and (
                    arm in ARMS or control in ARMS or c["rq"] == "RQ5"
                ):
                    rq.append(dict(rq=c["rq"], **contrast(name, a, u, arm, control)))
    reviews = []
    for name in DOCS + EHR:
        for arm in ARMS[1:]:
            subset = [r for r in rows if r["dataset"] == name and r["arm"] == arm]
            if not subset:
                continue
            edits = sum(int(x["changed"]) for x in subset)
            if edits != sum(x["decision"] == "repaired" for x in subset):
                raise ValueError("Review accounting drift")
            reviews.append(
                dict(
                    dataset=name,
                    arm=arm,
                    n=len(subset),
                    active=sum(
                        x["decision"] not in ("", "skipped", "invalid_parent")
                        for x in subset
                    ),
                    proposed=sum(int(x["proposed"]) for x in subset),
                    changed=edits,
                )
            )
    return {
        "metrics.csv": metrics,
        "contrasts.csv": contrasts,
        "reviews.csv": reviews,
        "questions.csv": rq,
    }


def verify(folder=STUDY):
    rec = json.loads((folder / "receipts.json").read_text())
    for f in (
        "paired.csv",
        "metrics.csv",
        "contrasts.csv",
        "usage.csv",
        "reviews.csv",
        "questions.csv",
    ):
        if sha256((folder / f).read_bytes()).hexdigest() != rec["sha256"][f]:
            raise ValueError(f"Changed artifact {f}")
    for f, content in summarize(history.rows(folder / "paired.csv")).items():
        if (folder / f).read_bytes() != csv_bytes(content):
            raise ValueError(f"Cannot reproduce {f}")
    if (
        rec["study"]["protocol"]
        != sha256((STUDY / "protocol.md").read_bytes()).hexdigest()
        or rec["study"]["runner"]
        != sha256(
            Path(__file__).with_name("source_controls.py").read_bytes()
        ).hexdigest()
    ):
        raise ValueError("Changed study")
    usage = history.rows(folder / "usage.csv")
    if (
        rec["attempts"] != sum(int(r["calls"]) for r in usage)
        or rec["predictions"] != 1200
        or rec["model"] != "gpt-6-luna"
    ):
        raise ValueError("Invalid receipt")
    print(
        "600 pairs, 1200 new predictions,",
        rec["attempts"],
        "calls, USD",
        round(sum(float(r["usd"]) for r in usage), 6),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    verify(export(args.export) if args.export else STUDY)
