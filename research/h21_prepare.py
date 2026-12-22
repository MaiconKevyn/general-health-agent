"""Verify paired Luna candidates and checkpoint local comparisons, without model calls."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
import os
from pathlib import Path
import random
from time import monotonic

from healthbench import database, grounding, evaluation
from healthbench.prepare import ROOT, digest
from healthbench.run import read
from . import (
    h20_sample,
    h21_local,
    h456_controls,
    sample_sets,
    sihrd9,
    sihrd9_score,
    discovery,
    transfer,
)
from .ablation_runner import protocol, store

STUDY = h20_sample.STUDY.parent / "h21"
SEED = 20261223


def prepare(args):
    args.model = sihrd9.MODEL
    cfg, cohort = h20_sample.inputs(args)
    if store.fingerprint(cfg) != read(h20_sample.STUDY / "receipts.json")["journal"]:
        raise ValueError("Changed H.14 inputs")
    h456_controls.check_predictions()
    discovery.control(args.base)
    rng = random.Random(SEED)
    pairs = {}
    for name, positions in cfg["sample_order"].items():
        cases, indices = sample_sets.load(name, args.source)
        if positions != indices:
            raise ValueError("Changed order")
        for i, case in zip(indices, cases, strict=True):
            mirror, (question, dialect, base, facts, _) = cohort[name, i]
            if name == "sihrd9":
                raw = read(args.base / "predictions" / f"{i}.json")
                pred = grounding.apply(mirror, raw)
                clock = None
            else:
                folder = (
                    "d1-transfer-2026-12-19/validated"
                    if name in transfer.SIZES
                    else "baseline-d1/predictions"
                )
                pred = read(ROOT / "runs" / folder / (case.key + ".json"))
                if (
                    pred["key"] != case.key
                    or case.db != mirror
                    or question != case.question
                ):
                    raise ValueError("Mismatched D.1 input")
                clock = case.reference_time
            if pred["model"] != sihrd9.MODEL or pred.get("invalid"):
                raise ValueError("Unexpected D.1 source")
            pairs[name, i] = (
                dict(
                    question=question,
                    dialect=dialect,
                    clock=clock,
                    base=base,
                    other=pred["sql"],
                    reverse=bool(rng.getrandbits(1)),
                ),
                mirror,
                facts,
            )
    config = dict(
        protocol="h21-local-v1",
        parent=store.fingerprint(cfg),
        sample_order=cfg["sample_order"],
        model=args.model,
        max_calls=0,
        seed=SEED,
        local=digest(Path(h21_local.__file__)),
        runner=digest(Path(__file__)),
        plan=digest(STUDY / "protocol.md"),
        inputs=store.fingerprint([v[0] for v in pairs.values()]),
        d1_sqlite=digest(ROOT / "experiments/2026-12-20-cm/inputs.json"),
        d1_duck=read(sihrd9.STUDY / "summary.json")["predictions_sha256"],
    )
    return config, pairs


def evaluate_local(name, item, db, post, scorers):
    pair, path, facts = item

    def execute(sql):
        if db is not None:
            return sihrd9_score.execute(db, sql, series=True)
        if name in transfer.SIZES:
            sql = post(sql, current_time=pair["clock"])
        elif name == "ehrsql":
            sql = scorers[2].post_process_sql(sql)
        elif name == "spider":
            sql = scorers[0].replace_cur_year(scorers[0].postprocess(sql))
        return database.execute(path, sql, 60 if name in transfer.SIZES else 30)

    start = monotonic()
    check = h21_local.compare(
        pair["base"], pair["other"], pair["dialect"], facts, execute
    )
    return dict(pair=pair, check=check, seconds=monotonic() - start)


def run(args):
    cfg, pairs = prepare(args)
    post = transfer.scorer()[0]
    scorers = evaluation.scorers()
    with store.journal(args.out, cfg) as log:
        for name, positions in cfg["sample_order"].items():
            duck = name == "sihrd9"
            with (
                sihrd9.connect(args.db) if duck else nullcontext() as db,
                ThreadPoolExecutor(1 if duck else 4) as pool,
            ):
                jobs = {}
                counts = Counter()
                for i in positions:
                    key = protocol.case_key(name, i, "h21")
                    old = log.get("stage", key, log.identity)
                    if old is None:
                        jobs[
                            pool.submit(
                                evaluate_local, name, pairs[name, i], db, post, scorers
                            )
                        ] = key
                    else:
                        counts[old["check"]["route"]] += 1
                for future in as_completed(jobs):
                    stage = future.result()
                    log.put("stage", jobs[future], log.identity, stage)
                    counts[stage["check"]["route"]] += 1
                print(name, dict(counts), flush=True)
        if log.count("stage") != 600:
            raise ValueError("Incomplete comparisons")
        log.seal("local", ("stage",))


if __name__ == "__main__":
    os.umask(0o077)
    parser = argparse.ArgumentParser()
    for name in ("base", "h10", "h14", "source", "db", "inventory", "previous", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
