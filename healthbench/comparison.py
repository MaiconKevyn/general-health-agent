"""Paired comparison for one or more reference baselines on the same audited cases."""

import csv
from collections import Counter

from .run import save


def changes(pairs, old, new):
    n = len(pairs)
    before = sum(p[f"correct_{old}"] for p in pairs)
    after = sum(p[f"correct_{new}"] for p in pairs)
    return {
        "n": n,
        f"correct_{old}": before,
        f"correct_{new}": after,
        "gained": sum(not p[f"correct_{old}"] and p[f"correct_{new}"] for p in pairs),
        "lost": sum(p[f"correct_{old}"] and not p[f"correct_{new}"] for p in pairs),
        "delta_pp": round(100 * (after - before) / n, 4) if n else None,
    }


def check_scores(summary, rows):
    for name, stats in summary["datasets"].items():
        group = [r for r in rows if r["dataset"] == name]
        if Counter(r["status"] for r in group) != stats["status"] or any(
            (r["correct"] == "True")
            != (r["status"] in ("correct_sql", "correct_abstention"))
            for r in group
        ):
            raise ValueError("Scores disagree with case statuses")


def variant(scores):
    return scores["protocol"].get("variant", "a")


def validate_pair(before, after):
    old, new = variant(before), variant(after)
    allowed = {
        "b": {"a"},
        "b1": {"a", "b", "b2"},
        "b2": {"a", "b", "b1"},
        "c1": {"a", "b", "b1", "b2"},
        "c2": {"a", "b", "b1", "b2", "c1"},
        "c3": {"a", "b", "b1", "b2", "c1", "c2"},
    }
    if old not in allowed.get(new, set()):
        raise ValueError("Incompatible or repeated baseline")
    fields = ["dataset", "audit", "model", "evidence", "agent", "sdk"]
    if old != "a":
        fields.extend(["linking", "pydantic"])
    for key in fields:
        if before["protocol"][key] != after["protocol"][key]:
            raise ValueError(f"Incompatible {key}")
    if before["scorer_sha256"] != after["scorer_sha256"]:
        raise ValueError("Incompatible evaluator")


def compare_runs(folder, previous, current):
    scores, rows = current
    new = variant(scores)
    check_scores(scores, rows)
    pairs = [
        dict(
            key=r["key"],
            dataset=r["dataset"],
            db=r["db"],
            answerable=r["answerable"] == "True",
            linked_columns=r["linked_columns"],
            **{f"correct_{new}": r["correct"] == "True", f"status_{new}": r["status"]},
        )
        for r in rows
    ]
    if new == "b2":
        for p, r in zip(pairs, rows, strict=True):
            plan = r.get("plan")
            p["intent"] = plan["intent"] if plan else None
            p["output_width"] = len(plan["output_columns"]) if plan else None

    comparisons = {}
    hashes = {new: scores["prediction_sha256"]}
    for before, earlier in previous:
        old = variant(before)
        if old in comparisons:
            raise ValueError("Repeated baseline")
        validate_pair(before, scores)
        check_scores(before, earlier)
        hashes[old] = before["prediction_sha256"]
        for p, r, s in zip(pairs, rows, earlier, strict=True):
            if any(r[k] != s[k] for k in ("key", "dataset", "db", "answerable")):
                raise ValueError("Misaligned cases")
            if old != "a" and r["linked_columns"] != s["linked_columns"]:
                raise ValueError(f"Different value linking for {r['key']}")
            p[f"correct_{old}"] = s["correct"] == "True"
            p[f"status_{old}"] = s["status"]
            change = (
                "same"
                if r["correct"] == s["correct"]
                else ("gained" if r["correct"] == "True" else "lost")
            )
            p["change" if new == "b" else f"change_vs_{old}"] = change
            if old == "b2":
                r["plan_b2"] = s.get("plan")
            r[f"sql_{old}"] = s["sql"]
            r[f"status_{old}"] = s["status"]
            r[f"change_vs_{old}"] = change

        datasets = {}
        for name in scores["datasets"]:
            group = [p for p in pairs if p["dataset"] == name]
            ans = [p for p in group if p["answerable"]]
            subsets = {
                "all": group,
                "answerable": ans,
                "unanswerable": [p for p in group if not p["answerable"]],
                "linked_answerable": [p for p in ans if p["linked_columns"]],
                "unlinked_answerable": [p for p in ans if not p["linked_columns"]],
                "linked": [p for p in group if p["linked_columns"]],
            }
            datasets[name] = {
                sub: changes(items, old, new) for sub, items in subsets.items()
            }
        comparisons[old] = datasets

    with (folder / "comparison.csv").open("w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=pairs[0].keys())
        writer.writeheader()
        writer.writerows(pairs)
    details = (
        {"datasets": comparisons["a"]} if new == "b" else {"comparisons": comparisons}
    )
    save(folder / "comparison.json", {**hashes, **details})
    return comparisons


def compare(folder, previous, current):
    """Single comparison, retaining the original A-to-B API."""
    return compare_runs(folder, [previous], current)[variant(previous[0])]
