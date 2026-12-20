"""Post-scoring diagnostics of projection width, including empty result sets."""

import argparse
import csv
from collections import Counter
from contextlib import closing
from pathlib import Path

from healthbench.database import authorize, connect
from healthbench.datasets import load
from healthbench.evaluation import scorers
from healthbench.run import read

from .replay import check_inputs
from .tables import PROJECTION, PROJECTION_STUDY, ROOT, SIZES, csv_bytes, verify


def width(case, sql):
    spider, _, ehr = scorers()
    if case.dataset == "ehrsql":
        sql = ehr.post_process_sql(sql)
    elif case.dataset == "spider":
        sql = spider.replace_cur_year(spider.postprocess(sql))
    # Ask SQLite for result metadata only. Include columns expanded from stars.
    with closing(connect(case.db)) as db:
        db.set_authorizer(authorize)
        query = sql.strip().rstrip(";")
        return len(db.execute(f"SELECT * FROM (\n{query}\n) LIMIT 0").description)


def describe(dataset, subset, pairs):
    counts = Counter()
    for gold, old, new, ok_old, ok_new in pairs:
        if subset == "single" and gold != 1 or subset == "multiple" and gold == 1:
            continue
        counts["n"] += 1
        counts["b1_width_ok"] += old == gold
        counts["c1_width_ok"] += new == gold
        counts["b1_ex"] += ok_old
        counts["c1_ex"] += ok_new
        if new == gold and old != gold:
            counts["width_fixed"] += 1
            counts["ex_gains_fixed"] += ok_new and not ok_old
        if old == gold and new != gold:
            counts["width_broken"] += 1
            counts["ex_losses_broken"] += ok_old and not ok_new
        counts["ex_gain"] += ok_new and not ok_old
        counts["ex_loss"] += ok_old and not ok_new
    fields = (
        "n b1_width_ok c1_width_ok width_fixed width_broken ex_gains_fixed "
        "ex_losses_broken b1_ex c1_ex ex_gain ex_loss"
    ).split()
    return dict(dataset=dataset, subset=subset, **{f: counts[f] for f in fields})


def projection_widths(study, runs):
    verify(study)
    manifest = read(study / "manifest.json")
    cases = [c for name in SIZES for c in load(name)]
    with (study / "outcomes.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    variants = ("b1", "c1")
    for v in variants:
        check_inputs(runs / PROJECTION[v], manifest["runs"][v], cases)
    outcomes = [[r for r in rows if r["variant"] == v] for v in variants]
    grouped = {d: [] for d in SIZES}
    for c, before, after in zip(cases, *outcomes, strict=True):
        if c.gold is None or any(
            r["status"] not in ("correct_sql", "wrong_result") for r in (before, after)
        ):
            continue
        dims = [
            width(
                c, read(runs / PROJECTION[v] / "predictions" / f"{c.key}.json")["sql"]
            )
            for v in variants
        ]
        grouped[c.dataset].append(
            (
                width(c, c.gold),
                *dims,
                before["status"] == "correct_sql",
                after["status"] == "correct_sql",
            )
        )
    return csv_bytes(
        [
            describe(d, sub, pairs)
            for d, pairs in grouped.items()
            for sub in ("all", "single", "multiple")
        ]
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=PROJECTION_STUDY)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = projection_widths(args.study, args.runs)
    with args.output.open("xb") as f:
        f.write(result)
    print(result.decode())
