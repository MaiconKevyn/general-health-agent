"""Paired local H.20 extension. Only new reviews reach the provider."""

import argparse
from collections import Counter
from contextlib import closing, nullcontext
from importlib.metadata import version
import os
from pathlib import Path
from time import monotonic

from healthbench import database, grounding
from healthbench.prepare import digest
from healthbench.run import read
from . import h20, h14_tables, sihrd9, source_controls as source
from .ablation_runner import protocol, store
from .ablation_runner.__main__ import provider

STUDY = source.STUDY.parents[1] / "h20"


def inputs(args):
    args.datasets = protocol.DATASETS
    args.variants = list(source.CONTROLS)
    args.rep = 1
    args.scope = "development"
    args.max_calls = 600
    cfg, items, hashes = protocol.preflight(args, source.Paper2)
    jobs = source.prepare(args, cfg, items, hashes)
    rec = read(source.STUDY / "receipts.json")
    manifest = args.h14 / "h14.json"
    if digest(manifest) != read(h14_tables.STUDY / "receipts.json")["manifests"]["h14"]:
        raise ValueError("Changed EHR predictions")
    expected = read(manifest)
    cohort = {}
    with store.journal(args.previous) as parent:
        if (
            parent.identity != rec["journal"]
            or parent.get("seal", "generation", parent.identity)["digest"]
            != rec["seals"]["generation"]
            or parent.config["model"] != sihrd9.MODEL
            or any(
                cfg[k] != parent.config[k]
                for k in (
                    "sample_order",
                    "study",
                    "runtime",
                    "positions",
                    "inputs",
                    "audit",
                )
            )
        ):
            raise ValueError("Unexpected controls")
        parent.check_seal("generation")
        for name, order in cfg["sample_order"].items():
            for j, i in enumerate(order):
                job, views, mirror = jobs[name, i]
                if name in protocol.plan.CLINICAL:
                    file = f"{name}/h14-{j}.json"
                    if digest(args.h14 / file) != expected[file]:
                        raise ValueError("Changed shared prediction")
                    sql = grounding.apply(mirror, read(args.h14 / file))["sql"]
                else:
                    pred = parent.get(
                        "prediction", protocol.case_key(name, i, "h14_nodoc")
                    )["final"]
                    if pred["invalid"]:
                        raise ValueError("Invalid control")
                    sql = pred["sql"]
                view = views["nodoc"]
                cohort[name, i] = (
                    mirror,
                    (
                        job["question"],
                        job["dialect"],
                        sql,
                        view["catalog"][1],
                        view["graph"],
                    ),
                )
    cfg["runtime"]["packages"].update({k: version(k) for k in ("duckdb", "PyYAML")})
    if cfg["runtime"] != rec["runtime"] or len(cohort) != 600:
        raise ValueError("Runtime or cohort drift")
    cfg.update(
        protocol="h20-v1",
        requested=["h20"],
        arms=["h20"],
        expected=dict(predictions=600),
        extension=dict(
            code=digest(Path(h20.__file__)),
            runner=digest(Path(__file__)),
            protocol=digest(STUDY / "protocol.md"),
            parent=digest(source.STUDY / "receipts.json"),
            ehr=digest(manifest),
        ),
    )
    return cfg, cohort


def collect(args, log, cohort):
    stats = Counter()
    for (name, i), (mirror, params) in cohort.items():
        key = protocol.case_key(name, i, "h20")

        def inspect(name=name, mirror=mirror, params=params):
            start = monotonic()
            with (
                sihrd9.connect(args.db)
                if name == "sihrd9"
                else closing(database.connect(mirror)) as db
            ):
                result = h20.prepare(db, *params)
            return dict(job=result, elapsed_s=monotonic() - start)

        stage = log.once("stage", key, log.identity, inspect)
        stats.update(stage["job"]["tests"])
        stats["reviews"] += int(bool(stage["job"]["choices"]))
    print("Local checks", dict(stats), flush=True)
    with provider(args.model) as client:
        transport = store.Transport(log, client)
        for n, (name, i) in enumerate(cohort, 1):
            key = protocol.case_key(name, i, "h20")
            job = log.get("stage", key, log.identity)["job"]

            def predict(job=job, key=key):
                result = h20.review(job, transport.client(key), args.model)
                return dict(
                    sql=result["sql"],
                    invalid=False,
                    decision=result["decision"],
                    changed=result["sql"] != job["draft"],
                )

            log.once("prediction", key, [log.identity, job], predict)
            if n % 100 == 0:
                print(n, "/ 600", log.count("call"), "reviews", flush=True)
    if (
        log.count("prediction") != 600
        or log.count("attempt") != stats["reviews"]
        or log.count("call") != stats["reviews"]
    ):
        raise ValueError("Incomplete generation")
    log.seal("generation", ("prediction", "call", "attempt", "intent", "stage", "cap"))
    log.once("complete", "generation", log.identity, lambda: True)


def score(args, log):
    from . import source_control_tables as prior, sihrd9_score
    from .discovery_score import connection
    from .ablation_runner import evaluate

    log.check_seal("generation")
    prior.verify()
    rows = prior.merge(prior.history.rows(prior.STUDY / "paired.csv"))
    for name, order in log.config["sample_order"].items():
        refs = evaluate.references(name, args)
        duck = name == "sihrd9"
        judge = sihrd9_score.evaluator(args.source) if duck else None
        group = sorted(
            (r for r in rows if r["dataset"] == name), key=lambda r: int(r["pair"])
        )
        with connection(args.db, log.folder) if duck else nullcontext() as db:
            if duck:
                sihrd9_score.resources(db)
            for j, (i, r) in enumerate(zip(order, group, strict=True), 1):
                key = protocol.case_key(name, i, "h20")
                pred = log.get("prediction", key)
                if int(r["pair"]) != j:
                    raise ValueError("Pair drift")

                def measure(pred=pred, r=r, ref=refs[i], judge=judge):
                    if not pred["changed"]:
                        return dict(status=r["h14_nodoc"], cm=r["h14_nodoc_cm"])
                    result = evaluate.assess(*ref, pred, db, judge)
                    if result["answerable"] != bool(int(r["answerable"])):
                        raise ValueError("Answerability drift")
                    return dict(
                        status=result["status"],
                        cm="" if result["cm"] is None else f"{result['cm']:.12f}",
                    )

                log.once("score", key, [log.identity, pred], measure)
    if log.count("score") != 600:
        raise ValueError("Missing scores")
    log.seal("scoring", ("score",))
    log.once("complete", "scoring", log.identity, lambda: True)


def main():
    parser = argparse.ArgumentParser()
    for name in ("base", "h10", "h14", "source", "db", "inventory", "previous", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--model", choices=("simulation", sihrd9.MODEL), default="simulation"
    )
    args = parser.parse_args()
    cfg, cohort = inputs(args)
    with store.journal(args.out, cfg) as log:
        collect(args, log, cohort)
        score(args, log)
        print("Sealed", args.model, log.count("score"), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    main()
