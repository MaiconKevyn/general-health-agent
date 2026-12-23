"""Rebuild public P9.1 aggregates from the sealed local run. No SQL evaluation or API."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from pathlib import Path
import sqlite3

import numpy as np

from healthbench import datasets
from healthbench.prepare import digest
from healthbench.run import read
from . import transfer
from .ablation_runner import evaluate, store
from .paper2 import Paper2
from .priority9_review import review

SUMMARY = "46bf2db0e8be45c13b2540ef8fc23b8e663df86ed8f42ca30c6316af26fbf2dc"
EHR = ("ehrsql", "eicu", "mimic_iii")
SPLITS = ("full", "development", "other")


def check(ok):
    if not ok:
        raise ValueError("P9.1 alignment or aggregate mismatch")


def write(path, rows):
    with path.open("x", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def groups(inventory):
    # Match annotations by ID, then use the verified inventory order.
    check(
        digest(transfer.REF)
        == "9d6bd4d6cadb50975c1aabf0d1dfb9c183ed391dcf086d7c9958dec95ac46ccb"
    )
    for n in transfer.SIZES:
        key = f"dataset/ehrsql/{n}/test.json"
        check(digest(transfer.DATA / key) == transfer.HASH[key])
    external, tags = transfer.load()
    templates = {
        r["id"]: transfer.norm(r["template"])
        for r in read(transfer.REF)
        if r["query"] not in ("null", None)
    }
    out = {}
    for n in (*EHR, "bird", "spider"):
        rows = (
            [c for c in external if c.dataset == n]
            if n in transfer.SIZES
            else datasets.load(n)
        )
        check([c.key for c in rows] == read(inventory / n / "evaluation.json")["keys"])
        if n in EHR:
            out[n] = [
                None
                if c.gold is None
                else (templates[c.id] if n == "ehrsql" else tags[c.key][0])
                for c in rows
            ]
        else:
            out[n] = [c.db.name for c in rows]
    return out


def weights(labels, rng, draws=10000):
    # A shared family gets the same multiplicity in every EHR schema.
    keys = sorted({k for group in labels for k in group if k is not None})
    w = rng.multinomial(len(keys), np.full(len(keys), 1 / len(keys)), size=draws)
    return {k: i for i, k in enumerate(keys)}, w


def bootstrap(labels, changes, design):
    index, w = design
    sizes = np.zeros(len(index), dtype=np.int64)
    sums = np.zeros_like(sizes)
    for key, change in zip(labels, changes, strict=True):
        check((key is None) == (change is None))
        if key is not None:
            sizes[index[key]] += 1
            sums[index[key]] += change
    denom = w @ sizes
    check(np.all(denom > 0))
    return 100 * (w @ sums) / denom


def bounds(values):
    lower, upper = np.percentile(values, [2.5, 97.5])
    return dict(low_pp=round(float(lower), 5), high_pp=round(float(upper), 5))


def metrics(r, split):
    item = r if split == "full" else r[split]
    counts = Counter(item["statuses"])
    a = item["answerable"]
    u = item["n"] - a
    hit = item["correct_sql"]
    missed = counts["missed"] + counts["abstained"]
    wrong = counts["wrong_result"] + counts["mismatch"]
    errors = a - hit - missed - wrong
    attempted = u - item["correct_abstention"]
    failed_u = attempted - counts["unanswerable_attempt"]
    check(errors >= 0 and failed_u >= 0 and item["attempts"] == a - missed + attempted)
    check(
        errors + failed_u
        == sum(
            v
            for k, v in counts.items()
            if k == "sql_error" or k.endswith(("Error", "Exception"))
        )
    )
    return dict(
        split=split,
        dataset=r["dataset"],
        arm=r["variant"].split("@")[0],
        n=item["n"],
        answerable=a,
        correct=hit,
        ex_pct=round(item["ex_pct"], 6),
        cm_pct=round(item["cm_pct"], 6),
        missed=missed,
        wrong_result=wrong,
        errors=errors,
        strict_sih=counts["exato"] if r["dataset"] == "sihrd9" else "",
        unanswerable=u,
        refused=item["correct_abstention"],
        attempted_unanswerable=attempted,
        errors_unanswerable=failed_u,
    )


def usage(log, s):
    latencies = defaultdict(list)
    for (key,) in log.db.execute("select key from events where kind='call'"):
        parts = key.split("/")
        cell = (
            (parts[1], "catalog")
            if parts[0] == "catalog"
            else (parts[0], parts[2].removesuffix("_draft"))
        )
        latencies[cell].append(log.get("call", key)["elapsed_s"])
    totals = evaluate.calls(log)
    rows = []

    def collect(n, arm, u):
        check(u == totals[n, arm] and "unpriced" not in u)
        times = latencies[n, arm]
        check(len(times) == u.get("calls", 0))
        mid, tail = np.percentile(times, [50, 95]) if times else ("", "")
        rows.append(
            dict(
                dataset=n,
                arm=arm,
                calls=len(times),
                input_tokens=u.get("prompt", 0),
                output_tokens=u.get("completion", 0),
                usd=round(u.get("estimated_usd", 0), 10),
                median_s=mid,
                p95_s=tail,
            )
        )

    for n, u in s["preparation"].items():
        collect(n, "catalog", u)
    for r in s["cells"]:
        if "unavailable" not in r:
            collect(r["dataset"], r["variant"].split("@")[0], r["incremental"])
    check(
        sum(x["calls"] for x in rows) == s["total_calls"] == 37191 and s["reused"] == 0
    )
    check(abs(sum(x["usd"] for x in rows) - 15.04222203) < 1e-8)
    return rows


def verify_cells(log, s):
    scores = {}
    for r in s["cells"]:
        n, a = r["dataset"], r["variant"].split("@")[0]
        if Paper2.unavailable(n, a):
            check("unavailable" in r)
            continue
        values = []
        dev = set(log.config["development"][n])
        for i in log.config["positions"][n]:
            k = f"{n}/{i}/{a}"
            pred = log.get("prediction", k)
            if a in Paper2.reuse:
                parent, stage = Paper2.reuse[a].split(".")
                check(
                    pred["parent"]
                    == store.fingerprint(
                        log.get("prediction", f"{n}/{i}/{parent}")[stage]
                    )
                )
            values.append(log.get("score", k, [log.identity, pred]))
        scores[n, a] = values
        for split in SPLITS:
            subset = (
                values
                if split == "full"
                else [
                    v
                    for i, v in enumerate(values)
                    if (i in dev) == (split == "development")
                ]
            )
            expected = r if split == "full" else r[split]
            for k, v in evaluate.summary(subset, []).items():
                if k != "paired":
                    check(expected[k] == v)
    check(len(scores) == 48 and sum(map(len, scores.values())) == 50593)
    return scores


def export(folder, inventory, out):
    check(store.fingerprint(read(folder / "summary.json")) == SUMMARY)
    reviewed = review(folder, inventory)
    s = read(folder / "summary.json")
    with closing(
        sqlite3.connect(
            (folder / "journal.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        )
    ) as conn:
        conn.execute("BEGIN")
        check(conn.execute("pragma integrity_check").fetchall() == [("ok",)])
        log = store.Journal(conn, folder)
        check(log.identity == s["protocol"])
        scores = verify_cells(log, s)
        costs = usage(log, s)
    cells = [
        metrics(r, split)
        for split in SPLITS
        for r in s["cells"]
        if "unavailable" not in r
    ]
    labels = groups(inventory)
    rng = np.random.default_rng(20261223)
    shared = weights([labels[n] for n in EHR], rng)
    designs = {n: shared if n in EHR else weights([labels[n]], rng) for n in labels}
    pairs = []
    ehr_draws = []
    for r in s["contrasts"]:
        n, a, b = r["dataset"], r["intervention"], r["control"]
        ci = dict(low_pp="", high_pp="")
        if n in labels:
            changes = [
                int(x["correct"]) - int(y["correct"]) if x["answerable"] else None
                for x, y in zip(scores[n, a], scores[n, b], strict=True)
            ]
            check(
                changes.count(1) == r["ex"]["gains"]
                and changes.count(-1) == r["ex"]["losses"]
            )
            draws = bootstrap(labels[n], changes, designs[n])
            ci = bounds(draws)
            if n in EHR and a == "h14" and b == "d1":
                ehr_draws.append(draws)
        for split in SPLITS:
            item = r if split == "full" else r[split]
            x, y = item["ex"], item["refusal"]
            pairs.append(
                dict(
                    split=split,
                    rq=r["rq"],
                    dataset=n,
                    arm=a,
                    control=b,
                    answerable=x["n"],
                    gains=x["gains"],
                    losses=x["losses"],
                    delta_pp=round(x["delta_pp"], 6),
                    unanswerable=y["n"],
                    refusal_gains=y["gains"],
                    refusal_losses=y["losses"],
                    **(ci if split == "full" else dict(low_pp="", high_pp="")),
                )
            )
    check(len(ehr_draws) == 3 and len(pairs) == 126)
    means = [
        dict(
            split=split,
            health_pp=round(v["health"], 6),
            ehr_pp=round(v["ehr"], 6),
            **(
                bounds(np.mean(ehr_draws, axis=0))
                if split == "full"
                else dict(low_pp="", high_pp="")
            ),
        )
        for split, v in reviewed["rq5_mean_pp"].items()
    ]
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("metrics", cells),
        ("contrasts", pairs),
        ("costs", costs),
        ("rq5", means),
    ):
        write(out / f"{name}.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("folder", "inventory", "out"):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    export(args.folder, args.inventory, args.out)
