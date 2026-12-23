"""Embed only aggregates from the public component tables in the offline panel."""

import csv
import json
from pathlib import Path

STUDY = Path(__file__).resolve().parents[1] / "experiments/ablation/components"
HISTORY = ("f5", "f6", "h15", "h16", "h17", "h18", "h19", "h20", "h21")


def records(name):
    with (STUDY / name).open() as stream:
        yield from csv.DictReader(stream)


def rq1_rows():
    rows = {(r["dataset"], r["variant"]): r for r in records("rq1.csv")}
    names = {
        "sihrd9": "SIHRD9",
        "ehrsql": "MIMIC-IV",
        "eicu": "eICU",
        "mimic_iii": "MIMIC-III",
        "health": "Saúde",
        "spider": "Spider",
        "bird": "BIRD",
        "refused": "Recusas",
    }
    for key, label in names.items():
        datasets = list(names)[:4] if key in ("health", "refused") else [key]
        field = "correct_refusals" if key == "refused" else "hits"
        n = sum(int(rows[d, "a"]["n"]) for d in datasets)
        yield [
            label,
            100 * len(datasets) - n if key == "refused" else n,
            *(
                sum(
                    int(rows.get((d, arm), rows[d, "c3"])[field] or 0) for d in datasets
                )
                for arm in ("a", "b", "c3", "c3r", "d1")
            ),
        ]


def tables():
    pairs, scoreboard = {}, {}
    history = {key: {} for key in HISTORY}
    for row in records("matrix.csv"):
        dataset, arm = row["dataset"], row["arm"]
        if row["family"] == "v2":
            key = " ".join(row[k] for k in ("rq", "arm", "control", "scope"))
            item = row["status"]
            if item == "disponivel":
                fields = (
                    "gains",
                    "losses",
                    "answerable",
                    "refusal_gains",
                    "refusal_losses",
                )
                item = [int(row[k]) for k in fields if row[k]]
            pairs.setdefault(key, {})[dataset] = item
        elif arm in history:
            history[arm][dataset] = [
                row["observed_control"],
                int(row["gains"]),
                int(row["losses"]),
                int(row["answerable"]),
            ]
    for row in records("catalog.csv"):
        if not row["arm"].startswith("h10"):
            continue
        board = scoreboard.setdefault(row["dataset"], {})
        for prefix, name in (("", "h10"), ("control_", row["control"])):
            values = [
                int(row["n"]),
                int(row[prefix + "hits"]),
                int(row["unanswerable"]),
                int(row[prefix + "refusals"] or 0),
            ]
            if board.setdefault(name, values) != values:
                raise ValueError("Inconsistent catalog")
    if len(scoreboard) != 6 or any(
        set(b) != {"h10", "d1", "h8"} for b in scoreboard.values()
    ):
        raise ValueError("Incomplete catalog")
    return dict(
        pairs=pairs, scoreboard=scoreboard, explored=history, rq1Rows=list(rq1_rows())
    )


def render(source):
    for name, data in tables().items():
        body = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
        body = body.replace('}, "', '},\n"')
        prefix = f"    const {name}="
        if source.count(prefix) != 1:
            raise ValueError(f"Missing or duplicate panel table: {name}")
        start = source.index(prefix) + len(prefix)
        _, end = json.JSONDecoder().raw_decode(source, start)
        if source[end : end + 1] != ";":
            raise ValueError("Expected a JSON literal")
        source = source[:start] + body + source[end:]
    return source
