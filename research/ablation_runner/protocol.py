"""Freeze the evaluation cohort and deterministic order separately from model inputs."""

from collections import Counter
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
import random
import sqlite3
import sys

from healthbench import cm
from healthbench.prepare import digest
from healthbench.run import read
from research import ablation_plan as plan, sample_sets, sihrd9, transfer
from research.semantics import DOCUMENT
from .arms import dependencies
from .context import Schema
from .store import fingerprint

DATASETS = tuple(read(plan.SPEC / "population.json"))
SEED = 20261221


class R1:
    name = "R1"
    groups = {}
    schema = Schema
    arms = plan.ARMS
    reuse = plan.REUSE

    @staticmethod
    def verify(checkout=False, inventory_path=None):
        rows = plan.verify(inventory_path=inventory_path)
        if checkout:
            files = read(plan.SPEC / "lock.json")["files"]
            # The local results index at 0c1ee7b is the only additional allowed digest.
            for name, expected in files.items():
                actual = digest(plan.ROOT / name)
                if (
                    name == "research/tracking_local.py"
                    and actual
                    == "bb343c2ebd1bfc55d4d4559f081ed0ca9113ab93a9f2d966cf15fe2622b74119"
                ):
                    continue
                if actual != expected:
                    raise ValueError(f"Source drift: {name}")
            if any(
                str(p.relative_to(plan.ROOT)) not in files
                for p in (plan.ROOT / "healthbench").rglob("*.py")
            ):
                raise ValueError("Unexpected agent module")
        return rows

    @staticmethod
    def versions():
        return read(plan.SPEC / "lock.json")["variants"]

    @staticmethod
    def unavailable(name, arm):
        if not available(name, arm):
            return "missing authorized dictionary"

    @staticmethod
    def predict(question, arm, key, parent, context):
        return question.predict(arm, key, parent, context)

    @staticmethod
    def runtime():
        return runtime()


def selection(arms, design=R1):
    required = set(arms)
    for arm in arms:
        required.update(dependencies(arm, design.reuse))
    if not required or not required.issubset(design.arms):
        raise ValueError("Unknown arm")
    return [arm for arm in design.arms if arm in required]


def order(arms, rng, design=R1):
    emitted = set()
    for arm in rng.sample(arms, len(arms)):
        for item in (*dependencies(arm, design.reuse), arm):
            if item not in emitted:
                emitted.add(item)
                yield item


def schedule(positions, arms, rep, design=R1):
    rng = random.Random(SEED + rep)
    cases = [(name, i) for name, items in positions.items() for i in items]
    rng.shuffle(cases)
    for name, i in cases:
        yield name, i, list(order(arms, rng, design))


def available(name, arm):
    return arm != "f6" or name == plan.SIH


def describe(rows, config, design=R1):
    totals = Counter(predictions=0, unavailable=0)
    for row in rows:
        name, arm = row["dataset"], row["version"].split("@")[0]
        if name in config["positions"] and arm in config["arms"]:
            n = len(config["positions"][name])
            totals["cells"] += 1
            totals["slots"] += n
            totals[
                "unavailable" if design.unavailable(name, arm) else "predictions"
            ] += n
    return dict(totals)


def runtime():
    folder = Path(__file__).parent
    return dict(
        runner={p.name: digest(p) for p in sorted(folder.glob("*.py"))},
        lock=digest(plan.SPEC / "lock.json"),
        plan=digest(Path(plan.__file__)),
        index=digest(plan.ROOT / "research/tracking_local.py"),
        python=sys.version,
        sqlite=sqlite3.sqlite_version,
        packages={
            name: version(name)
            for name in ("sqlparse", "sqlglot", "openai", "pydantic")
        },
    )


@dataclass(frozen=True)
class Input:
    path: Path
    question: str
    clock: str | None


def positions(scope, inputs, flags):
    if scope == "per-db":
        first = {}
        for i, item in enumerate(inputs):
            first.setdefault(item.path, i)
        return list(first.values())
    if scope == "smoke":
        return [0]
    if scope not in {"full", "development", "other"}:
        raise ValueError(scope)
    return [
        i
        for i, f in enumerate(flags)
        if scope == "full" or f == (scope == "development")
    ]


def preflight(args, design=R1):
    inventory = args.inventory
    rows = design.verify(checkout=True, inventory_path=inventory)
    cm.evaluator()
    population = read(inventory)
    selected = {}
    config = dict(
        protocol=design.name,
        runtime=design.runtime(),
        seed=SEED,
        rep=args.rep,
        model=args.model,
        max_calls=args.max_calls,
        scope=args.scope,
        requested=list(args.variants),
        arms=selection(args.variants, design),
        positions={},
        development={},
        inputs={},
        audit=digest(inventory),
    )
    hashes = {}
    for name in args.datasets:
        duck = name == plan.SIH
        if duck:
            if args.db is None or args.source is None:
                raise ValueError("SIHRD9 requires --db and --source")
            if digest(args.source / "knowledge/sihrd9.yaml") != DOCUMENT:
                raise ValueError("Changed dictionary")
            config["runtime"]["packages"]["duckdb"] = version("duckdb")
            config["runtime"]["packages"]["PyYAML"] = version("PyYAML")
        if name in transfer.SIZES:
            transfer.verify()
        cases, labels = sample_sets.population(name, args.source)
        _, _, receipt = sample_sets.select(name, cases, labels)
        info = population[name]
        data = read(inventory.parent / name / "evaluation.json")
        keys = [c["id"] if duck else c.key for c in cases]
        if keys != data["keys"] or receipt["source_sha256"] != info["source"]:
            raise ValueError("Changed population")
        if not duck:
            evidence = (
                inventory.parent
                / ("transfer" if name in transfer.SIZES else name)
                / "audit.json"
            )
            if digest(evidence) != info["audit"]:
                raise ValueError("Changed reference audit")
        inputs = [
            Input(args.db, c["question"], None)
            if duck
            else Input(c.db, c.question, c.reference_time)
            for c in cases
        ]
        files = {item.path for item in inputs}
        for path in files:
            if path not in hashes:
                hashes[path] = digest(path)
        if sorted(hashes[p] for p in files) != info["database_hashes"]:
            raise ValueError("Changed database")
        alignment = fingerprint(
            [
                (k, hashes[c.path], c.question, c.clock)
                for k, c in zip(keys, inputs, strict=True)
            ]
        )
        config["inputs"][name] = alignment
        config["positions"][name] = positions(args.scope, inputs, data["development"])
        config["development"][name] = [
            i for i, flag in enumerate(data["development"]) if flag
        ]
        selected[name] = inputs
    config["expected"] = describe(rows, config, design)
    return config, selected, hashes


def case_key(name, i, arm):
    return f"{name}/{i}/{arm}"


def generate(log, transport, inputs, hashes, args, design=R1):
    from contextlib import ExitStack
    from research import h78_catalog
    from .arms import Question

    config = log.config
    models = {}
    docs = {}
    completed = 0
    total = config["expected"]["predictions"]
    versions = design.versions()
    with ExitStack() as stack:
        for name, i, arms in schedule(
            config["positions"], config["arms"], config["rep"], design
        ):
            item = inputs[name][i]
            path = item.path
            if (name, path) not in models:
                if name not in docs:
                    docs[name] = (
                        h78_catalog.public(name) if name in ("spider", "bird") else {}
                    )
                db = (
                    stack.enter_context(sihrd9.connect(path))
                    if name == plan.SIH
                    else None
                )
                schema = design.schema(
                    name, path, hashes[path], args.source, transport, docs[name], db
                )
                if db is not None:
                    definitions = " ".join(schema.external.entries.values()).casefold()
                    if any(c.question.casefold() in definitions for c in inputs[name]):
                        raise ValueError("Question in external definitions")
                models[name, path] = schema
            schema = models[name, path]
            question = Question(schema, item.question, item.clock)
            preds = {}
            identity = fingerprint(
                [log.identity, schema.identity, item.question, item.clock]
            )
            for arm in arms:
                if design.unavailable(name, arm):
                    continue
                key = case_key(name, i, arm)
                parent = None
                if arm in design.reuse:
                    source, stage = design.reuse[arm].split(".")
                    parent = preds[source][stage]
                context = [identity, versions[arm]["sha256"], parent]
                preds[arm] = design.predict(question, arm, key, parent, context)
                completed += 1
            if completed % 1000 < len(arms) or completed == total:
                print(
                    f"Checked {completed}/{total} predictions, {transport.attempts} attempts",
                    flush=True,
                )
    if log.count("prediction") != total or completed != total:
        raise ValueError("Incomplete generation")
    log.seal(
        "generation",
        (
            "prediction",
            "call",
            "attempt",
            "intent",
            "stage",
            "mirror",
            "cardinality",
            "cap",
        ),
    )
    log.once(
        "complete",
        "generation",
        log.identity,
        lambda: dict(predictions=total, calls=log.count("call")),
    )
