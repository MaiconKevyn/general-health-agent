"""Offline paired scoring. Keep the individual plans in the private run."""

from contextlib import nullcontext
import json
from pathlib import Path

from healthbench import grounding
from healthbench.cm import component_match
from healthbench.prepare import digest
from healthbench.run import read, freeze
from . import h1, sample_local, sample_sets, semantics_tables, sihrd9_score
from .discovery_score import connection
from .tables import csv_bytes


def historical(args, position, published):
    path = args.prior / "predictions/f6" / f"{position}.json"
    pred = read(path)
    h1.verify_record(pred, position, "f6")
    rec = read(args.prior / "scores" / f"f6-{position}.json")
    outcome = rec["outcome"]
    status = outcome["status"]
    if (
        rec["prediction"] != digest(path)
        or rec["ordinal"] != position
        or rec["arm"] != "f6"
        or rec["usage"] != sihrd9_score.bill(pred)
        or int(published["pair"]) != position + 1
        or published["f6"]
        != (status if status in semantics_tables.STATUSES else "failed")
        or published["f6_cm"] != f"{outcome['cm']:.12f}"
    ):
        raise ValueError("Historical outcome drift")
    return pred, outcome


def assess(case, reference, pred, catalog, db=None, judge=None):
    grounded = grounding.apply(catalog, pred)
    sql = grounded.get("sql")
    if db is not None:
        return sihrd9_score.evaluate(
            db, judge, case, reference, sql, pred.get("invalid"), series=True
        )
    return dict(
        status=sample_local.evaluate(case, grounded, reference),
        cm=component_match(case.gold, sql),
    )


def measure(args, name, jobs, receipts, ids):
    cases, positions = sample_sets.load(name, args.source)
    folder = args.out / name
    target = folder / "scores"
    target.mkdir(exist_ok=True)
    duck = name == "sihrd9"
    judge = None
    if duck:
        h1.history(args)
        published = semantics_tables.rows(semantics_tables.STUDY / "paired.csv")
        judge = sihrd9_score.evaluator(args.source)
        gold = json.loads(
            (args.source / "eval/gold_v32.json").read_text(),
            object_hook=sihrd9_score.decode,
        )["cases"]
        refs = [gold[c["id"]]["rows"] for c in cases]
        audit = args.base / "audit.log"
    else:
        refs = sample_local.audit(folder, name, cases)
        audit = folder / "audit.json"
    if digest(audit) != read(args.out / "config.json")["inputs"][name]["audit"]:
        raise ValueError("Changed audit")
    rows = []
    with connection(args.db, args.out) if duck else nullcontext() as db:
        if duck:
            sihrd9_score.resources(db)
        for i, (case, pos, ref, raw) in enumerate(
            zip(cases, positions, refs, jobs, strict=True)
        ):
            if json.loads(raw)["question"] != (
                case["question"] if duck else case.question
            ):
                raise ValueError("Misaligned question")
            catalog = args.base / "catalog.sqlite" if duck else case.db
            row = dict(
                dataset=name,
                pair=i + 1,
                answerable=int(duck or case.gold is not None),
                control=h1.controls(name)[0],
            )
            for arm in h1.controls(name):
                if arm == "f6":
                    pred, outcome = historical(args, pos, published[pos])
                else:
                    path = h1.prediction(args.out, name, i, arm)
                    key = digest(path)
                    if key != receipts[str(path.relative_to(args.out))]:
                        raise ValueError("Changed response")
                    pred = read(path)
                    h1.verify(pred, i, arm, raw)
                    dest = target / path.name
                    if not dest.exists():
                        outcome = assess(case, ref, pred, catalog, db, judge)
                        freeze(dest, dict(response=key, outcome=outcome))
                    rec = read(dest)
                    if rec["response"] != key:
                        raise ValueError("Stale outcome")
                    outcome = rec["outcome"]
                if pred["response_id"] in ids:
                    raise ValueError("Repeated response")
                ids.add(pred["response_id"])
                prefix = "h1" if arm == "h1" else "base"
                row[prefix] = outcome["status"]
                row[prefix + "_cm"] = (
                    f"{outcome['cm']:.12f}" if row["answerable"] else ""
                )
                for k, v in sihrd9_score.bill(pred).items():
                    row[prefix + "_" + k] = v
                if arm == "h1":
                    row["basis"] = pred.get("details", {}).get("time_basis", "invalid")
                    row["check"] = pred.get("time_check", "invalid")
            rows.append(row)
            if (i + 1) % 25 == 0:
                print(name, i + 1, "pairs", flush=True)
    return rows


def score(args):
    jobs = h1.load(args.out)
    receipts = read(args.out / "responses.json")
    if len(receipts) != 1100:
        raise ValueError("Incomplete collection")
    freeze(
        args.out / "scoring.json",
        dict(
            config=digest(args.out / "config.json"),
            responses=digest(args.out / "responses.json"),
            script=digest(Path(__file__)),
            scorer=digest(Path(sihrd9_score.__file__)),
        ),
    )
    ids = set()
    rows = []
    for name in h1.DATASETS:
        rows.extend(measure(args, name, jobs[name], receipts, ids))
    if len(ids) != 1200:
        raise ValueError("Missing pairs")
    (args.out / "paired.csv").write_bytes(csv_bytes(rows))
    from .h1_tables import summarize

    metrics, usage = summarize(rows)
    (args.out / "metrics.csv").write_bytes(csv_bytes(metrics))
    (args.out / "usage.csv").write_bytes(csv_bytes(usage))
    freeze(
        args.out / "receipts.json",
        dict(
            config=read(args.out / "config.json"),
            scoring=read(args.out / "scoring.json"),
            tables={
                k: digest(args.out / k)
                for k in ("paired.csv", "metrics.csv", "usage.csv")
            },
        ),
    )
