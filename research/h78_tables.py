"""Offline verification of paired dictionary ablations and preparation cost."""

import argparse
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from . import h456_tables as last
from .discovery_tables import holm, mcnemar
from .semantics_tables import rows
from .tables import csv_bytes
from .variability_tables import cost

STUDY = last.STUDY.parent / "2026-12-21-h78"
ARMS = ("h7", "h8")
FILES = ("metrics.csv", "contrasts.csv", "usage.csv", "coverage.csv")


def combine(results):
    history = last.combine(
        rows(last.STUDY / "controls.csv"), rows(last.STUDY / "paired.csv")
    )
    if len(results) != 1200:
        raise ValueError("Incomplete batch")
    for j, row in enumerate(history):
        for arm, r in zip(ARMS, results[2 * j : 2 * j + 2], strict=True):
            if (r["dataset"], r["pair"], r["arm"]) != (
                row["dataset"],
                row["pair"],
                arm,
            ):
                raise ValueError("Pair mismatch")
            count = int(r["definitions"])
            if not 0 <= count <= 12 or (
                arm == "h7"
                and row["dataset"] in {"ehrsql", "eicu", "mimic_iii"}
                and count
            ):
                raise ValueError("Invalid retrieval")
            if int(row["answerable"]):
                if not 0 <= float(r["cm"]) <= 1 or r["status"] in {
                    "",
                    "correct_abstention",
                    "unanswerable_attempt",
                }:
                    raise ValueError("Invalid outcome")
            elif r["cm"] or r["status"] not in {
                "correct_abstention",
                "unanswerable_attempt",
                "invalid",
                "sql_error",
            }:
                raise ValueError("Invalid refusal")
            row[arm] = r["status"]
            row[arm + "_cm"] = r["cm"]
            row[arm + "_count"] = count
    return history


def summarize(results, preparation):
    metrics = list(last.verify()[0])
    data = combine(results)
    contrasts, ledger, coverage = [], [], []
    tests = {}
    for name, n in last.old.EXPECTED.items():
        group = [r for r in data if r["dataset"] == name]
        a = [r for r in group if int(r["answerable"])]
        u = [r for r in group if not int(r["answerable"])]
        if len(a) != n or len(group) != 100:
            raise ValueError("Denominator drift")
        for arm in ARMS:
            earlier = [m["arm"] for m in metrics if m["dataset"] == name]
            hits = Counter(r[arm] for r in a)
            accepted = sum(hits[k] for k in last.old.HITS)
            executed = sum(hits[k] for k in last.old.EXECUTED)
            missed = sum(hits[k] for k in last.old.MISSES)
            refused = sum(r[arm] == "correct_abstention" for r in u)
            invalid = sum(r[arm] == "invalid" for r in u)
            scores = [float(r[arm + "_cm"]) for r in a]
            metrics.append(
                dict(
                    dataset=name,
                    arm=arm,
                    n=n,
                    accepted=accepted,
                    ex=f"{100 * accepted / n:.4f}",
                    cm=f"{100 * mean(scores):.4f}",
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
            ledger.append(
                last.usage(
                    [r for r in results if r["dataset"] == name and r["arm"] == arm],
                    name,
                    arm,
                )
            )
            for ctrl in earlier:
                g, lost = last.prior.changes(a, ctrl, arm)
                rg, rl = last.prior.changes(u, ctrl, arm, {"correct_abstention"})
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
            for active in (True, False):
                subset = [r for r in group if bool(r[arm + "_count"]) == active]
                eligible = [r for r in subset if int(r["answerable"])]
                g, lost = last.prior.changes(eligible, "d1", arm)
                coverage.append(
                    dict(
                        dataset=name,
                        arm=arm,
                        definitions=int(active),
                        total=len(subset),
                        n=len(eligible),
                        gains=g,
                        losses=lost,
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
    for r in preparation:
        if (
            cost(r) != Decimal(r["usd"])
            or not 0 <= int(r["kept"]) <= int(r["fields"]) <= 40
            or float(r["elapsed_s"]) < 0
        ):
            raise ValueError("Invalid catalog receipt")
    return metrics, contrasts, ledger, coverage


def verify():
    info = json.loads((STUDY / "receipts.json").read_text())
    if (
        info["config"]["previous"]
        != sha256((last.STUDY / "receipts.json").read_bytes()).hexdigest()
        or info["config"]["protocol"] != info["hashes"]["protocol.md"]
        or info["config"]["model"] != "gpt-6-luna"
    ):
        raise ValueError("Historical drift")
    for file in (*FILES, "protocol.md", "paired.csv", "preparation.csv"):
        if sha256((STUDY / file).read_bytes()).hexdigest() != info["hashes"][file]:
            raise ValueError("Study drift")
    prep = rows(STUDY / "preparation.csv")
    if len(prep) != len(info["config"]["responses"]):
        raise ValueError("Missing preparation cost")
    result = summarize(rows(STUDY / "paired.csv"), prep)
    for file, table in zip(FILES, result, strict=True):
        if csv_bytes(table) != (STUDY / file).read_bytes():
            raise ValueError("Table drift")
    return result


def catalog_receipts(out, jobs):
    from . import h78, sihrd9_score
    from healthbench.run import read
    from healthbench.linking.induction import assemble

    names = {
        json.loads(s)["catalog"]: name for name, batch in jobs.items() for s in batch
    }
    ledger = []
    for i, (key, part) in enumerate(h78.parts(out)):
        r = read(out / "dictionaries" / f"{i}.json")
        doc = assemble([(part, r)])
        ledger.append(
            dict(
                dataset=names[key],
                fields=len(part["fields"]),
                kept=sum(len(t["columns"]) for t in doc["tables"].values()),
                **sihrd9_score.bill(r),
            )
        )
    return ledger


def check_files(out, jobs, paired):
    """Reconcile each published row with the original private checkpoints."""
    from . import h1, h78, sihrd9_score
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
        h78.verify(pred, i, arm, jobs[name][i])
        saved = read(path.parent / "scores" / path.name)
        outcome = saved["outcome"]
        if key != receipts[str(path.relative_to(out))] or key != saved["response"]:
            raise ValueError("Changed prediction")
        expected = dict(
            status=outcome["status"],
            definitions=pred["definitions"],
            cm="" if outcome["cm"] is None else f"{outcome['cm']:.12f}",
            **sihrd9_score.bill(pred),
        )
        if any(r[k] != str(v) for k, v in expected.items()):
            raise ValueError("Changed paired outcome")


def export(out):
    from . import h78
    from .variability_generate import private
    from healthbench.run import freeze, read
    from healthbench.prepare import digest

    out = private(out)
    jobs = h78.load(out)
    cfg = read(out / "scoring.json")
    if cfg["config"] != digest(out / "config.json") or any(
        digest(Path(__file__).with_name(k)) != v for k, v in cfg["modules"].items()
    ):
        raise ValueError("Config drift")
    dest = out / "results"
    dest.mkdir(exist_ok=True)
    prep = catalog_receipts(out, jobs)
    paired = rows(out / "paired.csv")
    result = summarize(paired, prep)
    check_files(out, jobs, paired)
    for file, table in zip(
        ("preparation.csv", "paired.csv", *FILES), (prep, paired, *result), strict=True
    ):
        (dest / file).write_bytes(csv_bytes(table))
    hashes = {f: digest(dest / f) for f in ("preparation.csv", "paired.csv", *FILES)}
    freeze(
        dest / "receipts.json",
        dict(
            config=read(out / "config.json"),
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
