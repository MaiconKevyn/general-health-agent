"""Local scoring for the original EHRSQL splits. No provider calls."""

import argparse
import hashlib
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

from healthbench.database import execute
from healthbench.run import read, save
from healthbench.score import estimate_usd
from .transfer import CLOCK, RUN, VARIANTS, load, validated, answer_hash, scorer


def full_hash(rows):
    # Same comparison as EHRSQL, but without its first-100 truncation.
    return answer_hash(str(sorted(map(str, rows))))


def gold_index(items, audit, post, process, pool):
    def one(pair):
        c, record = pair
        if c.gold is None:
            return c.key, None
        rows = execute(c.db, post(c.gold, current_time=CLOCK), 60)
        if answer_hash(process(rows)) != record["result"]:
            raise ValueError(f"Changed gold result {c.key}")
        return c.key, (record["result"], full_hash(rows), record["all_null"], len(rows))

    return dict(pool.map(one, zip(items, audit, strict=True)))


def score(c, pred, ref, post, process):
    if pred["key"] != c.key or pred["model"] != "gpt-6-luna":
        raise ValueError(c.key)
    if pred.get("invalid"):
        return "invalid", False
    if pred["sql"] is None:
        return ("missed" if ref else "correct_abstention"), False
    try:
        rows = execute(c.db, post(pred["sql"], current_time=CLOCK), 60)
    except (ValueError, sqlite3.Error, OverflowError):
        return "sql_error", False
    if ref is None:
        return "unanswerable_attempt", False
    hit = answer_hash(process(rows)) == ref[0]
    return ("correct_sql" if hit else "wrong_result"), full_hash(rows) == ref[1]


def collect(follow=False, workers=4, replay=False):
    items, groups = load()
    audit = validated(items)
    post, process = scorer()
    # Each group is encoded by a numeric ordinal only, without template text.
    ids = {x: i + 1 for i, x in enumerate(sorted({x for x, _ in groups.values()}))}
    target = RUN / ("rescored" if replay else "scored")
    target.mkdir(exist_ok=True)
    with ThreadPoolExecutor(workers) as pool:
        gold = gold_index(items, audit, post, process, pool)

        def one(job):
            v, c, path = job
            pred = read(path)
            result_path = target / v / path.name
            fingerprint = hashlib.sha256(path.read_bytes()).hexdigest()
            if result_path.exists() and not replay:
                if read(result_path)["prediction"] != fingerprint:
                    raise ValueError(f"Changed prediction {path}")
                return
            status, full = score(c, pred, gold[c.key], post, process)
            tag, shared = groups.get(c.key, (None, False))
            price = estimate_usd(pred)
            if price is None:
                raise ValueError(f"No cost estimate for {path}")
            save(
                result_path,
                dict(
                    variant=v,
                    dataset=c.dataset,
                    ordinal=c.id,
                    db=c.db.stem,
                    answerable=int(c.gold is not None),
                    status=status,
                    elapsed_s=pred["elapsed_s"],
                    input=pred["usage"]["prompt_tokens"],
                    output=pred["usage"]["completion_tokens"],
                    usd=f"{price:.9f}",
                    family=ids.get(tag, 0),
                    shared=int(shared),
                    full_match=int(full),
                    null_only=int(bool(gold[c.key] and gold[c.key][2])),
                    over100=int(bool(gold[c.key] and gold[c.key][3] > 100)),
                    prediction=fingerprint,
                    response=pred["response_id"],
                    linked=pred.get("linked_columns", 0),
                ),
            )

        todo = {}
        for v in VARIANTS:
            (target / v).mkdir(exist_ok=True)
            todo[v] = {c.key + ".json": c for c in items}
        while True:
            jobs = []
            for v, current in todo.items():
                folder = RUN / v / "predictions"
                for path in sorted(folder.glob("*.json")):
                    if path.name in current:
                        jobs.append((v, current.pop(path.name), path))
            if jobs:
                list(pool.map(one, jobs))
            pending = sum(map(len, todo.values()))
            if jobs:
                print(
                    f"Scored {len(items) * len(VARIANTS) - pending}, {pending} pending",
                    flush=True,
                )
            if not pending:
                break
            if not follow:
                raise ValueError(f"Missing {pending} predictions")
            if not jobs:
                time.sleep(10)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--follow", action="store_true")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    collect(**vars(parser.parse_args()))
