"""Public H.20 audit from anonymous ordinals. No model, DB or SDK for verification."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from . import source_control_tables as prior
from .tables import csv_bytes

STUDY = prior.STUDY.parents[1] / "h20"
CONTROLS = ("h14_nodoc", "h14")
PROBES = ("weak", "supported", "indistinct", "unsupported", "failed", "out_of_scope")
HITS = prior.history.old.HITS


def base():
    return prior.merge(prior.history.rows(prior.STUDY / "paired.csv"))


def summarize(rows):
    data = base()
    for r, x in zip(data, rows, strict=True):
        if (r["dataset"], r["pair"]) != (x["dataset"], str(x["pair"])):
            raise ValueError("Misaligned H.20 pair")
        counts = [int(x[k]) for k in PROBES]
        changed = int(x["changed"])
        if (
            min(counts) < 0
            or sum(counts) > 4
            or changed != int(x["decision"] == "repaired")
            or not 0 <= int(x["cue"]) <= int(bool(sum(counts[:2])))
            or x["decision"] not in prior.history.CHANGES | prior.history.PRESERVED
            or bool(sum(counts[:2])) != (x["decision"] != "skipped")
            or not changed
            and (x["status"], x["cm"]) != (r["h14_nodoc"], r["h14_nodoc_cm"])
            or int(r["answerable"])
            and not 0 <= float(x["cm"]) <= 1
        ):
            raise ValueError("Inconsistent H.20 trace")
        r.update(
            h20=x["status"],
            h20_cm=x["cm"],
            trace=x,
            review=bool(sum(counts[:2])),
            probes=sum(counts[:-1]),
        )
    metrics, contrasts, coverage = [], [], []
    for name, names in prior.GROUPS.items():
        group = [r for r in data if r["dataset"] in names]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        for arm in (*CONTROLS, "h20"):
            s = Counter(r[arm] for r in a)
            hits = sum(s[k] for k in HITS)
            executed = sum(s[k] for k in prior.history.old.EXECUTED)
            missed = sum(s[k] for k in prior.history.old.MISSES)
            refused = sum(r[arm] in prior.REFUSAL for r in u)
            invalid = sum(r[arm] == "invalid" for r in u)
            metrics.append(
                dict(
                    dataset=name,
                    arm=arm,
                    n=len(a),
                    accepted=hits,
                    ex=f"{100 * hits / len(a):.4f}",
                    cm=f"{100 * mean(float(r[arm + '_cm']) for r in a):.4f}",
                    strict=s["exato"] if name == "sihrd9" else "",
                    executed=executed,
                    missed=missed,
                    failures=len(a) - missed - executed,
                    unanswerable=len(u),
                    refused=refused,
                    attempts=len(u) - refused - invalid,
                    invalid_u=invalid,
                )
            )
        contrasts.extend(prior.contrast(name, a, u, "h20", arm) for arm in CONTROLS)
        misses = [r for r in a if r["h14_nodoc"] not in HITS]
        coverage.append(
            dict(
                dataset=name,
                questions=len(group),
                cases_probed=sum(bool(r["probes"]) for r in group),
                queries=sum(r["probes"] for r in group),
                **{k: sum(int(r["trace"][k]) for r in group) for k in PROBES},
                reviews=sum(r["review"] for r in group),
                changed=sum(int(r["trace"]["changed"]) for r in group),
                cue=sum(int(r["trace"]["cue"]) for r in group),
                errors_with_cue=sum(int(r["trace"]["cue"]) for r in misses),
                errors=len(misses),
                errors_reviewed=sum(r["review"] for r in misses),
                full_only_reviewed=sum(
                    r["review"] and r["h14"] in HITS for r in misses
                ),
            )
        )
    return {
        "metrics.csv": metrics,
        "contrasts.csv": contrasts,
        "coverage.csv": coverage,
    }


def distinctive_cue(job):
    """Post hoc lexical overlap on the full question, independent of the response."""
    from healthbench.linking.conflicts import tokens
    from healthbench.linking.documentation import terms

    words = set(terms(job["question"]))
    for choice in job["choices"]:
        old, alt = choice["current"], choice["alternative"]
        entries = job["entries"]
        if words & (tokens(alt, entries[alt]) - tokens(old, entries[old])):
            return True
    return False


def export(folder):
    from .ablation_runner import evaluate, protocol, store

    with store.journal(folder) as log:
        cfg = log.config
        if cfg["model"] != "gpt-6-luna" or cfg["protocol"] != "h20-v1":
            raise ValueError("Expected real H.20")
        for step in ("generation", "scoring"):
            log.check_seal(step)
            if not log.get("complete", step, log.identity):
                raise ValueError("Incomplete study")
        rows = []
        times = Counter()
        ids = set()
        for r in base():
            name = r["dataset"]
            i = cfg["sample_order"][name][int(r["pair"]) - 1]
            key = protocol.case_key(name, i, "h20")
            stage = log.get("stage", key, log.identity)
            times[name] += stage["elapsed_s"]
            job = stage["job"]
            pred = log.get("prediction", key, [log.identity, job])
            result = log.get("score", key, [log.identity, pred])
            call = log.get("call", key + "/0")
            if bool(call) != bool(job["choices"]) or pred["changed"] != (
                job["draft"] != pred["sql"]
            ):
                raise ValueError("Review drift")
            if call:
                if (
                    call["model"] != cfg["model"]
                    or not call["id"]
                    or call["tier"] not in ("default", "standard")
                ):
                    raise ValueError("Unexpected model or tier")
                ids.add(call["id"])
            rows.append(
                dict(
                    dataset=name,
                    pair=r["pair"],
                    **result,
                    decision=pred["decision"],
                    cue=int(distinctive_cue(job)),
                    changed=int(pred["changed"]),
                    **{k: job["tests"].count(k) for k in PROBES},
                )
            )
        if (
            len(ids) != log.count("call")
            or len(ids) != log.count("attempt")
            or len(rows) != 600
        ):
            raise ValueError("Incomplete calls")
        usage = evaluate.calls(log)
        ledger = []
        for name in sorted(times):
            u = usage[name, "h20"]
            if u["unpriced"] or u["reused"]:
                raise ValueError("Unexpected usage")
            ledger.append(
                dict(
                    dataset=name,
                    calls=u["calls"],
                    prompt=u["prompt"],
                    completion=u["completion"],
                    local_seconds=f"{times[name]:.4f}",
                    api_seconds=f"{u['seconds']:.4f}",
                    usd=f"{u['estimated_usd']:.9f}",
                )
            )
        files = {"paired.csv": rows, "usage.csv": ledger, **summarize(rows)}
        rec = dict(
            model=cfg["model"],
            protocol=cfg["protocol"],
            extension=cfg["extension"],
            journal=log.identity,
            calls=len(ids),
            seals={k: log.get("seal", k)["digest"] for k in ("generation", "scoring")},
            sha256={k: sha256(csv_bytes(v)).hexdigest() for k, v in files.items()},
        )
        dest = folder / "results"
        dest.mkdir(exist_ok=True)
        for k, v in files.items():
            (dest / k).write_bytes(csv_bytes(v))
        (dest / "receipts.json").write_text(
            json.dumps(rec, indent=2, sort_keys=True) + "\n"
        )
        return dest


def verify(folder=STUDY):
    prior.verify()
    rec = json.loads((folder / "receipts.json").read_text())
    for name, p in dict(
        parent=prior.STUDY / "receipts.json",
        protocol=STUDY / "protocol.md",
        runner=Path(__file__).with_name("h20_sample.py"),
        code=Path(__file__).with_name("h20.py"),
    ).items():
        if sha256(p.read_bytes()).hexdigest() != rec["extension"][name]:
            raise ValueError("Changed input " + name)
    tables = summarize(prior.history.rows(folder / "paired.csv"))
    for k in ("paired.csv", "usage.csv", *tables):
        content = (folder / k).read_bytes()
        if (
            sha256(content).hexdigest() != rec["sha256"][k]
            or k in tables
            and content != csv_bytes(tables[k])
        ):
            raise ValueError("Changed table " + k)
    ledger = prior.history.rows(folder / "usage.csv")
    counts = {x["dataset"]: x["reviews"] for x in tables["coverage.csv"][:6]}
    if (
        rec["model"] != "gpt-6-luna"
        or rec["protocol"] != "h20-v1"
        or sum(counts.values()) != rec["calls"]
        or len(ledger) != 6
        or counts != {x["dataset"]: int(x["calls"]) for x in ledger}
    ):
        raise ValueError("Invalid H.20 receipt")
    print("H.20", rec["calls"], "reviews, USD", sum(float(x["usd"]) for x in ledger))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    verify(export(args.export) if args.export else STUDY)
