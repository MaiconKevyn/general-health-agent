"""Check a completed selection journal and emit only aggregate usage. No provider."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from math import ceil
from pathlib import Path
import sqlite3
from statistics import median

from healthbench.components.repair import TRIGGERS
from . import report
from .journal import fingerprint, price
from .replay import MODEL
from .selection import ARMS, Selection


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def events(db, kind):
    return {
        key: json.loads(data)
        for key, data in db.execute(
            "SELECT key,payload FROM events WHERE kind=? ORDER BY rowid", (kind,)
        )
    }


def review(db, archive):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Integrity")
    cfg = events(db, "config")["run"]
    require(
        tuple(cfg["configs"]) == ARMS
        and cfg["model"] == MODEL
        and cfg["scope"] == "full"
        and cfg["reuse"] == archive.identity
        and cfg["repair_source"] == archive.supplement,
        "Different run or sources",
    )
    plan = events(db, "audit")["selection"]
    pred, score = events(db, "prediction"), events(db, "score")
    expected = {
        f"{name}/{i}/{arm}"
        for name, indexes in archive.positions.items()
        for i in indexes
        for arm in ARMS
    }
    require(pred.keys() == score.keys() == expected, "Incomplete selection")
    paid, reused = events(db, "call"), events(db, "reused")
    require(paid.keys() == events(db, "intent").keys(), "Unconfirmed request")
    require(not paid.keys() & reused.keys(), "Paid twice")
    require(len({r["id"] for r in paid.values()}) == len(paid), "Repeated response")
    for call in paid.values():
        require(
            call["model"] == MODEL
            and price(call) == call["usd"]
            and call["usd"] is not None,
            "Unknown model or price",
        )
    require(sum(r["usd"] for r in paid.values()) <= 2, "Budget")
    requests = defaultdict(list)
    for (key,) in db.execute(
        "SELECT key FROM events WHERE kind IN ('call','reused') ORDER BY rowid"
    ):
        requests[key.rsplit("/", 1)[0]].append(key)
    for key, entry in reused.items():
        source = entry["source"]
        historical = (
            archive.get("call", key)
            if source == "full-repair/" + key
            else archive.prior.payload("call", source)
        )
        require(
            source in ("full-repair/" + key, key.rsplit("/", 1)[0] + "/c3/0")
            and historical
            and entry == dict(historical, source=source),
            "Different reuse source",
        )
    drafts, rows = {}, []
    for name in report.DATASETS:
        metrics, calls = Counter(), []
        for i in archive.positions[name]:
            scope = f"{name}/{i}"
            keys = [scope + "/" + a for a in ARMS]
            baseline, draft, selected = [pred[k] for k in keys]
            require(baseline == archive.baseline(scope), "Baseline mismatch")
            reviewed = draft["signal"] in TRIGGERS
            require(
                draft["calls"] == 1
                and draft["signal"] == selected["first_signal"]
                and selected["calls"] == len(requests[scope]) == 1 + int(reviewed)
                and (reviewed or draft == selected),
                "Unexpected revision",
            )
            first = requests[scope][0]
            source = reused.get(first, {}).get("source")
            drafts[scope] = first.split("/")[-1], source
            metrics["questions"] += 1
            if source:
                metrics[
                    "supplement" if source.startswith("full-repair/") else "c3"
                ] += 1
            else:
                metrics["new_drafts"] += 1
            calls.extend(paid[k] for k in requests[scope] if k in paid)
            if reviewed:
                metrics["reviews"] += 1
                metrics["reviews_reused"] += requests[scope][1] in reused
                metrics["changed"] += draft["sql"] != selected["sql"]
                metrics[draft["signal"]] += 1
            known = archive.scored(scope)
            for k in keys:
                query = pred[k]["sql"], pred[k]["signal"] == "invalid"
                require(
                    score[k]["answerable"] == score[keys[0]]["answerable"],
                    "Denominator",
                )
                if query in known:
                    require(score[k] == known[query], "Inconsistent score")
                    metrics["scores_reused"] += 1
                else:
                    require(k != keys[0], "Missing D.1 score")
                    known[query] = score[k]
        times = sorted(r["elapsed_s"] for r in calls)
        rows.append(
            dict(
                dataset=name,
                **{
                    k: metrics[k]
                    for k in (
                        "questions",
                        "c3",
                        "supplement",
                        "new_drafts",
                        "reviews",
                        "reviews_reused",
                        *TRIGGERS,
                        "changed",
                        "scores_reused",
                    )
                },
                calls=len(calls),
                usd=f"{sum(r['usd'] for r in calls):.9f}",
                median_s=f"{median(times):.3f}" if times else "",
                p95_s=f"{times[ceil(0.95 * len(times)) - 1]:.3f}" if times else "",
            )
        )
    require(requests.keys() == drafts.keys(), "Unexpected requests")
    require(
        fingerprint(sorted(drafts.items())) == plan["manifest"],
        "Different draft manifest",
    )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--reuse", type=Path, required=True)
    parser.add_argument("--reuse-repair", type=Path, required=True)
    args = parser.parse_args()
    archive = Selection(args.reuse, args.reuse_repair)
    uri = (args.folder / "journal.sqlite").resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        print(report.dump(review(db, archive)), end="")


if __name__ == "__main__":
    main()
