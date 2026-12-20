"""Score E predictions privately, one question at a time, with fixed D.1 series rules."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import time

from healthbench import grounding
from healthbench.prepare import digest
from healthbench.run import read, freeze, save
from . import discovery as study
from . import sihrd9 as adapter
from . import sihrd9_score as evaluator


def connection(path, out):
    # A private spill directory avoids sharing DuckDB temporary files across studies.
    import duckdb

    return duckdb.connect(
        str(path),
        read_only=True,
        config={
            "enable_external_access": False,
            "allow_unsigned_extensions": False,
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
            "threads": 8,
            "memory_limit": "20GB",
            "max_temp_directory_size": "8GB",
            "temp_directory": str(out / "spill"),
        },
    )


def assess(db, judge, case, target, pred, catalog, cache):
    result = grounding.apply(catalog, pred)
    sql = result.get("sql")
    reused = sql is not None and sql in cache
    if reused:
        outcome = cache[sql]
    else:
        outcome = evaluator.evaluate(
            db, judge, case, target, sql, pred.get("invalid"), series=True
        )
        if sql and outcome["status"] in evaluator.ACCEPTED | {"mismatch"}:
            cache[sql] = outcome
    return dict(
        outcome=outcome,
        reused=reused,
        validation=result["grounding"],
        usage=evaluator.bill(pred),
        tier=pred["tier"],
    )


def score(out, base, source, db_path, follow):
    adapter.verify(base, db_path)
    _, jobs = study.load(out)
    if read(out / "config.json")["control"] != digest(base / "config.json"):
        raise ValueError("Changed control")
    cases = adapter.inputs(source)
    for arm in study.VARIANTS:
        if [j["question"] for j in jobs[arm]] != [c["question"] for c in cases]:
            raise ValueError("Question alignment")
    study.control(base)
    judge = evaluator.evaluator(source)
    gold = json.loads(
        (source / "eval/gold_v32.json").read_text(), object_hook=evaluator.decode
    )["cases"]
    folder = out / "scores"
    folder.mkdir(exist_ok=True)
    freeze(
        folder / "config.json",
        dict(
            inputs=digest(out / "config.json"),
            script=digest(Path(__file__)),
            scorer=digest(Path(evaluator.__file__)),
        ),
    )
    ids = set()
    hashes = {k: sha256() for k in study.VARIANTS}
    counts = Counter()
    start = time.monotonic()
    last = None
    with connection(db_path, out) as db:
        evaluator.resources(db)
        for n, (i, arm) in enumerate(study.schedule(), 1):
            if i != last:
                cache = {}
                last = i
            path = study.prediction(out, i, arm)
            deadline = time.monotonic() + 600
            while follow and not path.exists() and time.monotonic() < deadline:
                time.sleep(2)
            pred = read(path)
            study.verify_record(pred, i, arm)
            if pred["response_id"] in ids:
                raise ValueError("Repeated generation")
            ids.add(pred["response_id"])
            key = digest(path)
            hashes[arm].update(key.encode())
            case = cases[i]
            dest = folder / f"{arm}-{i}.json"
            if not dest.exists():
                row = assess(
                    db,
                    judge,
                    case,
                    gold[case["id"]]["rows"],
                    pred,
                    base / "catalog.sqlite",
                    cache,
                )
                save(dest, dict(row, ordinal=i, arm=arm, prediction=key))
            record = read(dest)
            if (record["ordinal"], record["arm"], record["prediction"]) != (
                i,
                arm,
                key,
            ):
                raise ValueError("Score mismatch")
            counts[record["outcome"]["status"]] += 1
            if n % 25 == 0:
                print(
                    n,
                    "scored",
                    round(time.monotonic() - start, 1),
                    "seconds",
                    dict(counts),
                    flush=True,
                )
    adapter.verify(base, db_path)
    if len(ids) != study.N * len(study.VARIANTS):
        raise ValueError("Missing generations")
    freeze(
        out / "receipts.json",
        dict(
            ids=len(ids),
            predictions={arm: v.hexdigest() for arm, v in hashes.items()},
            statuses=dict(counts),
        ),
    )
