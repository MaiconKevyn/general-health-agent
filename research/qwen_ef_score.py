"""Execute the locked Qwen arms without model calls. Keep SQL in private runs only."""

import json
from pathlib import Path

from healthbench import grounding
from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import qwen_ef as run, qwen_ef_tables as tables, sihrd9_score as scorer
from .discovery_score import connection


def assess(db, judge, case, target, pred, catalog, cache):
    validated = grounding.apply(catalog, pred)
    sql = validated.get("sql")
    reused = bool(sql and sql in cache)
    if reused:
        result = cache[sql]
    else:
        result = scorer.evaluate(
            db, judge, case, target, sql, pred.get("invalid", False), series=True
        )
        if sql and result["status"] in scorer.ACCEPTED | {"mismatch"}:
            cache[sql] = result
    usage = pred["usage"]
    return dict(
        pair=pred["ordinal"] + 1,
        arm=pred["arm"],
        level=case["difficulty"],
        status=result["status"],
        cm=f"{result['cm']:.12f}",
        reused=int(reused),
        validation=validated["grounding"]["status"],
        stop=pred["stop"],
        input=usage["prompt_eval_count"],
        output=usage["eval_count"],
        elapsed_s=pred["elapsed_s"],
        decode_s=usage["eval_duration"] / 1e9,
    )


def score(args, cases, sample=None):
    out = args.out
    items = sample if sample is not None else list(run.schedule(cases))
    if sample is not None:
        from .qwen_ef_sample import snapshot

        hashes = snapshot(out, items)
    else:
        hashes = run.inventory(out, cases)
    if hashes != read(
        out / ("sample_responses.json" if sample is not None else "responses.json")
    ):
        raise ValueError("Predictions changed after generation")
    freeze(
        out / "receipt.json",
        dict(
            predictions=hashes,
            sample=digest(out / "sample.md.json") if sample is not None else None,
            config=digest(out / "config.json"),
            script=digest(Path(__file__)),
            scoring=digest(Path(scorer.__file__)),
            validation=digest(Path(grounding.__file__)),
        ),
    )
    gold = json.loads(
        (args.source / "eval/gold_v32.json").read_text(), object_hook=scorer.decode
    )["cases"]
    judge = scorer.evaluator(args.source)
    folder = out / "scores"
    folder.mkdir(exist_ok=True)
    rows = []
    with connection(args.db, out) as db:
        scorer.resources(db)
        last = None
        for n, (i, arm) in enumerate(items, 1):
            if last != i:
                cache = {}
                last = i
            pred_path = run.path_for(out, i, arm)
            key = digest(pred_path)
            path = folder / f"{arm}-{i}.json"
            if not path.exists():
                case = cases[i]
                outcome = assess(
                    db,
                    judge,
                    case,
                    gold[case["id"]]["rows"],
                    read(pred_path),
                    args.base / "catalog.sqlite",
                    cache,
                )
                freeze(path, dict(prediction=key, outcome=outcome))
            record = read(path)
            row = record["outcome"]
            if record["prediction"] != key or (
                row["pair"],
                row["arm"],
                row["level"],
            ) != (i + 1, arm, cases[i]["difficulty"]):
                raise ValueError("Misaligned evaluation")
            rows.append(row)
            if n % 11 == 0:
                print(n, "of", len(items), "scored", flush=True)
    tables.publish(out, sorted(rows, key=lambda r: (r["pair"], r["arm"])))
