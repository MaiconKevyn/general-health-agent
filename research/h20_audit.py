"""Reconcile the H.20 audit against public paired outcomes. CLI verification is offline."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

from . import h14_errors as old, h20_tables as parent
from .tables import csv_bytes

STUDY = parent.STUDY.parent / "h20-audit"
BASE = "h14_nodoc"
PASS = {"weak", "supported"}
HITS = parent.HITS
rows = parent.prior.history.rows
FILES = ("annotations.csv", "routes.csv", "trials.csv", "details.csv")


def key(r):
    return r["dataset"], r["pair"]


def index(data):
    lookup = {key(x): x for x in data}
    if len(lookup) != len(data):
        raise ValueError("Duplicate pair")
    return lookup


def stage(counts):
    if any(counts[k] for k in PASS):
        return "review"
    if counts["indistinct"]:
        return "indistinct"
    if counts["unsupported"]:
        return "unsupported"
    if counts["failed"]:
        return "failed"
    if counts["out_of_scope"]:
        return "grammar"
    return "none"


def private_details(folder, run, h10):
    from healthbench import h11
    from healthbench.linking import conflicts
    from healthbench.run import read
    from .ablation_runner import store
    from . import h14_tables

    receipt = read(parent.STUDY / "receipts.json")
    config = read(h14_tables.STUDY.parent / "2026-12-21-h10/receipts.json")["config"]
    catalogs = {}
    source = []
    with store.journal(run) as log:
        log.check_seal("generation")
        if (
            log.identity != receipt["journal"]
            or log.get("seal", "generation")["digest"] != receipt["seals"]["generation"]
        ):
            raise ValueError("Wrong journal")
        for name, order in log.config["sample_order"].items():
            p = h10 / name / "jobs.json"
            if stamp(p) != config["inputs"][name]:
                raise ValueError("Context drift")
            jobs = read(p)
            for pair, i in enumerate(order, 1):
                path = folder / f"{name}-{pair}.json"
                if not path.exists():
                    continue
                catalog = json.loads(jobs[pair - 1])["catalog_id"]
                if catalog not in catalogs:
                    p = h10 / "catalogs" / (catalog + ".json")
                    if stamp(p) != config["catalogs"][catalog]:
                        raise ValueError("Catalog drift")
                    facts = read(p)["facts"]
                    catalogs[catalog] = conflicts.fields(
                        {
                            k: {t: v for t, v in f.items() if t != "documented"}
                            for k, f in facts.items()
                        }
                    )
                k = f"{name}/{i}/h20"
                job = log.get("stage", k)["job"]
                trigger = job["trigger"]
                binding = trigger
                if trigger == "aligned":
                    tree = h11.query(job["draft"], job["dialect"])
                    refs = conflicts.references(tree, catalogs[catalog])
                    binding = "no_conflict" if refs else "no_binding"
                call = log.get("call", k + "/0")
                choice = json.loads(call["content"])["choice"] if call else 0
                ordinal = 0
                if choice:
                    ordinal = [j for j, t in enumerate(job["tests"], 1) if t in PASS][
                        choice - 1
                    ]
                source.append(
                    dict(dataset=name, pair=pair, binding=binding, proposal=ordinal)
                )
    return source


def merge(folder):
    routes = index(rows(folder / "routes.csv"))
    details = index(rows(folder / "details.csv"))
    new = index(rows(folder / "annotations.csv"))
    history = index(rows(old.STUDY / "inventory.csv"))
    traces = index(rows(parent.STUDY / "paired.csv"))
    trials = defaultdict(list)
    for t in rows(folder / "trials.csv"):
        if t["test"] not in parent.PROBES or t["status"] not in HITS | {
            "sql_error",
            "wrong_result",
            "mismatch",
            "timeout",
        }:
            raise ValueError("Unexpected trial")
        trials[key(t)].append(t)
    result = []
    for r in parent.base():
        if not int(r["answerable"]):
            continue
        k = key(r)
        trace = traces[k]
        route = routes.pop(k)
        detail = details.pop(k)
        options = trials.pop(k, [])
        counts = Counter(t["test"] for t in options)
        if (
            counts != Counter({s: int(trace[s]) for s in parent.PROBES})
            or [int(t["option"]) for t in options] != list(range(1, len(options) + 1))
            or any(t["cue"] not in {"0", "1"} or not t["status"] for t in options)
            or bool(options) != (route["trigger"] in {"role", "order", "calendar"})
            or route["same"] not in {"0", "1"}
            or detail["binding"]
            not in (
                {"no_conflict", "no_binding"}
                if route["trigger"] == "aligned"
                else {route["trigger"]}
            )
            or trace["status"] != r[BASE]
        ):
            raise ValueError("Unpaired hypotheses")
        eligible = [t for t in options if t["test"] in PASS]
        hinted = [t for t in eligible if int(t["cue"])]
        proposal = int(detail["proposal"])
        if (
            bool(hinted) != bool(int(trace["cue"]))
            or bool(proposal) != (trace["decision"] == "uncited")
            or proposal
            and not any(int(t["option"]) == proposal for t in eligible)
        ):
            raise ValueError("Review mismatch")
        hit = r[BASE] in HITS
        cause = group = origin = uncertain = ""
        if not hit:
            if route["same"] == "1" and r[BASE] == r["h14"]:
                cause = history[k]["cause"]
                origin = "inherited"
            else:
                note = new.pop(k)
                cause = note["cause"]
                uncertain = note["multiple_or_uncertain"]
                if uncertain not in {"0", "1"}:
                    raise ValueError("Missing uncertainty marker")
                origin = "new"
            group = old.CATEGORIES[cause]
            if (cause == "abstain") != (r[BASE] in parent.prior.history.old.MISSES) or (
                group == "failure"
            ) != (
                r[BASE]
                not in parent.prior.history.old.EXECUTED
                | parent.prior.history.old.MISSES
            ):
                raise ValueError("Incompatible cause")

        def flips(batch, hit=hit):
            return int(any((t["status"] in HITS) != hit for t in batch))

        result.append(
            dict(
                dataset=k[0],
                pair=k[1],
                hit=int(hit),
                cause=cause,
                group=group,
                origin=origin,
                uncertain=uncertain,
                stage=stage(counts),
                binding=detail["binding"],
                options=len(options),
                reviewed=len(eligible),
                cue=int(bool(hinted)),
                flip=flips(options),
                review_flip=flips(eligible),
                cue_flip=flips(hinted),
                proposed_flip=flips(options[proposal - 1 : proposal])
                if proposal
                else 0,
                d1_flip=int((r["d1"] in HITS) != hit),
                h8_flip=int((r["h8"] in HITS) != hit),
                full_flip=int((r["h14"] in HITS) != hit),
            )
        )
    if (
        new
        or routes
        or details
        or trials
        or len(result) != 514
        or sum(r["hit"] for r in result) != 331
    ):
        raise ValueError("Unmatched audit")
    return result


def summarize(items):
    return dict(
        n=len(items),
        **{
            s: sum(r["stage"] == s for r in items)
            for s in (
                "none",
                "grammar",
                "unsupported",
                "indistinct",
                "failed",
                "review",
            )
        },
        **{
            s: sum(r[s] for r in items)
            for s in (
                "options",
                "reviewed",
                "cue",
                "flip",
                "review_flip",
                "cue_flip",
                "proposed_flip",
                "d1_flip",
                "h8_flip",
                "full_flip",
            )
        },
        union_flip=sum(max(r["d1_flip"], r["h8_flip"]) for r in items),
        any_flip=sum(max(r["d1_flip"], r["h8_flip"], r["flip"]) for r in items),
    )


def build(folder):
    data = merge(folder)
    missed = [r for r in data if not r["hit"]]
    totals = []
    for name, ds in parent.prior.GROUPS.items():
        for hit in (0, 1):
            part = [r for r in data if r["dataset"] in ds and r["hit"] == hit]
            totals.append(dict(dataset=name, baseline_hit=hit, **summarize(part)))
    trace = index(data)
    by_test = []
    trials = rows(folder / "trials.csv")
    for test in parent.PROBES:
        batch = [t for t in trials if t["test"] == test]
        correct = [t for t in batch if trace[key(t)]["hit"]]
        wrong = [t for t in batch if not trace[key(t)]["hit"]]
        by_test.append(
            dict(
                test=test,
                from_errors=len(wrong),
                accepted=sum(t["status"] in HITS for t in wrong),
                from_hits=len(correct),
                lost=sum(t["status"] not in HITS for t in correct),
            )
        )
    tables = {"inventory.csv": missed, "coverage.csv": totals, "probes.csv": by_test}
    for column in ("group", "cause"):
        summary = []
        for label, _ in Counter(r[column] for r in missed).most_common():
            part = [r for r in missed if r[column] == label]
            summary.append(
                dict(
                    category=label,
                    **{
                        name: sum(r["dataset"] == name for r in part)
                        for name in parent.prior.DOCS + parent.prior.EHR
                    },
                    **summarize(part),
                )
            )
        tables[column + "s.csv"] = summary
    return tables


def stamp(path):
    return sha256(path.read_bytes()).hexdigest()


def sources():
    return dict(
        parent=stamp(parent.STUDY / "receipts.json"),
        history=stamp(old.STUDY / "receipts.json"),
        runner=stamp(Path(__file__).with_name("h20_replay.py")),
        protocol=stamp(STUDY / "protocol.md"),
    )


def verify(folder=STUDY):
    parent.verify()
    old.verify()
    rec = json.loads((folder / "receipts.json").read_text())
    if rec["sources"] != sources():
        raise ValueError("Audit source drift")
    for f in FILES:
        if stamp(folder / f) != rec["sha256"][f]:
            raise ValueError("Changed input " + f)
    for f, table in build(folder).items():
        if (folder / f).read_bytes() != csv_bytes(table) or stamp(folder / f) != rec[
            "sha256"
        ][f]:
            raise ValueError("Changed table " + f)
    print("H.20 audit verified: 183 misses and 331 controls")


def export(args):
    folder = args.replay
    cfg = json.loads((folder / "config.json").read_text())
    if any(cfg[k] != v for k, v in sources().items() if k != "history"):
        raise ValueError("Different replay")
    (folder / "annotations.csv").write_bytes((STUDY / "annotations.csv").read_bytes())
    (folder / "details.csv").write_bytes(
        csv_bytes(private_details(folder, args.run, args.h10))
    )
    tables = build(folder)
    for f, table in tables.items():
        (folder / f).write_bytes(csv_bytes(table))
    rec = dict(
        sources=sources(),
        config=stamp(folder / "config.json"),
        sha256={f: stamp(folder / f) for f in (*FILES, *tables)},
    )
    (folder / "receipts.json").write_text(
        json.dumps(rec, indent=2, sort_keys=True) + "\n"
    )
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("replay", "run", "h10"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    verify(export(args) if args.replay else STUDY)
