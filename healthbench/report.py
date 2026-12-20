"""Make an offline case explorer. Embed no API credentials, IDs from the provider or result rows."""

import argparse
import csv
import hashlib
import json
from pathlib import Path

from .comparison import compare_runs
from .datasets import load
from .prepare import ROOT, digest
from .run import read


def load_report(folder):
    scores = read(folder / "summary.json")
    cases = {c.key: c for name in scores["datasets"] for c in load(name)}
    keys = read(folder / "dataset.json")["cases"]
    hashes = []
    with (folder / "cases.csv").open(newline="") as src:
        rows = list(csv.DictReader(src))
    if [r["key"] for r in rows] != keys:
        raise ValueError("Misaligned scores")
    for row in rows:
        case = cases[row["key"]]
        path = folder / "predictions" / f"{case.key}.json"
        hashes.append(digest(path))
        pred = read(path)
        row.update(question=case.question, gold=case.gold, sql=pred.get("sql"))
        if scores["protocol"].get("variant") == "b2":
            from .planning import PlannedQuery

            if not pred.get("invalid"):
                PlannedQuery.model_validate({"plan": pred["plan"], "sql": pred["sql"]})
            row["plan"] = pred.get("plan")
        if scores["protocol"].get("variant") in ("b", "b1", "b2", "c1", "c2", "c3"):
            row["linked_columns"] = pred["linked_columns"]
    if (
        hashlib.sha256("".join(hashes).encode()).hexdigest()
        != scores["prediction_sha256"]
    ):
        raise ValueError("Predictions have changed. Score this run again.")
    return scores, rows


def report(folder, compare_to=None):
    scores, rows = load_report(folder)
    comparison = {}
    if compare_to:
        folders = [compare_to] if isinstance(compare_to, (str, Path)) else compare_to
        comparison = compare_runs(
            folder, [load_report(Path(path)) for path in folders], (scores, rows)
        )
    data = json.dumps(
        {
            "rows": rows,
            "comparisons": comparison,
            "variant": scores["protocol"].get("variant", "a"),
            "stats": scores["datasets"],
            "model": scores["protocol"]["model"],
            "evidence": scores["protocol"]["evidence"],
        },
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    template = Path(__file__).with_name("report.html").read_text()
    (folder / "report.html").write_text(template.replace("__RUN_DATA__", data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "runs/baseline")
    parser.add_argument(
        "--compare",
        type=Path,
        nargs="+",
        help="Reference runs on the same cases, e.g. runs/baseline runs/baseline-b",
    )
    args = parser.parse_args()
    report(args.out, args.compare)
