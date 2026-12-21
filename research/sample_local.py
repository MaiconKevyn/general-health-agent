"""Local SQLite development runs on the fixed 100-case samples, separate from D.1."""

import argparse
from contextlib import closing
import fcntl
from pathlib import Path
import sqlite3

from healthbench.cm import component_match
from healthbench import combined, database, datasets, grounding, inference, ollama
from healthbench import run, score
from healthbench.linking.context import ContextBuilder
from healthbench.linking.contrasts import contrasts
from healthbench.linking.discovery import Discovery
from healthbench.linking.semantics import evidence, relationships, representations
from healthbench.prepare import digest
from . import sample_sets, transfer
from .variability_generate import private

SQLITE = (*datasets.SIZES, *transfer.SIZES)
ARMS = ("d1", "e1", "e2", "e3", "e4", "e5", "f1", "f2", "f3", "f4", "f5")


def audit(folder, dataset, items):
    if dataset in datasets.SIZES:
        run.validate(folder, items)
    else:
        population, _ = transfer.load()
        references = {r["key"]: r for r in transfer.validated(population)}
        run.freeze(folder / "dataset.json", dict(cases=[c.key for c in items]))
        run.freeze(folder / "audit.json", [references[c.key] for c in items])
    records = run.read(folder / "audit.json")
    for c, row in zip(items, records, strict=True):
        if (c.key, c.gold is not None) != (row["key"], row["answerable"]):
            raise ValueError("Changed audit")
    return records


def context(db, variant):
    if variant == "d1":
        return ContextBuilder.from_database(db).build
    with closing(database.connect(db)) as conn:
        tables = [
            r[0]
            for r in conn.execute("""SELECT name FROM pragma_table_list
                WHERE schema='main' AND type='table' AND name NOT GLOB 'sqlite_*'""")
        ]
        profile = Discovery.inspect(conn, tables, set())
        extra = contrasts(conn, tables)[variant] if variant in ("f1", "f2") else {}
        blocks = {}
        if variant == "f4":
            blocks[variant] = relationships(conn, tables, set(), profile)
        if variant == "f5":
            blocks[variant] = representations(conn, tables)

    def build(question):
        base = profile.evidence(
            variant if variant.startswith("e") else "e1", question, None
        )
        if blocks:
            return evidence(variant, question, base, blocks, None)
        return base | extra if extra else base

    return build


def generate(client, variant, ddl, question, clock, linked):
    if variant not in ARMS:
        raise ValueError(variant)
    if variant.startswith("f"):
        pred = inference.predict(
            client,
            client.model,
            ddl,
            question,
            linked,
            variant=variant if variant in ("f1", "f2") else "f3",
            reference_time=clock,
        )
    else:
        pred = combined.predict(client, client.model, ddl, question, clock, linked)
    if pred["usage"]["prompt_eval_count"] >= ollama.OPTIONS["num_ctx"]:
        raise ValueError("Context limit reached")
    return pred


def evaluate(case, pred, reference):
    if case.dataset in datasets.SIZES:
        return score.evaluate(case, pred)["status"]
    if pred.get("invalid"):
        return "invalid"
    if pred["sql"] is None:
        return "missed" if case.gold is not None else "correct_abstention"
    post, process = transfer.scorer()
    try:
        rows = database.execute(
            case.db, post(pred["sql"], current_time=case.reference_time), 60
        )
    except (ValueError, sqlite3.Error, OverflowError):
        return "sql_error"
    if case.gold is None:
        return "unanswerable_attempt"
    return (
        "correct_sql"
        if transfer.answer_hash(process(rows)) == reference["result"]
        else "wrong_result"
    )


def summarize(outcomes):
    from collections import Counter

    hits = Counter(row["status"] for row in outcomes if row["answerable"])
    refusals = Counter(row["status"] for row in outcomes if not row["answerable"])
    n = hits.total()
    return dict(
        cm_pct=100 * sum(r["cm"] for r in outcomes if r["answerable"]) / n
        if n
        else None,
        n=len(outcomes),
        answerable=n,
        accepted=hits["correct_sql"],
        ex_pct=100 * hits["correct_sql"] / n if n else None,
        missed=hits["missed"],
        unanswerable=refusals.total(),
        correct_abstentions=refusals["correct_abstention"],
        attempts=sum(refusals[k] for k in ("sql_error", "unanswerable_attempt")),
        invalid=hits["invalid"] + refusals["invalid"],
        answerable_statuses=dict(hits),
        unanswerable_statuses=dict(refusals),
    )


def model_pin(model):
    matches = [r for r in ollama.request("tags")["models"] if r["name"] == model]
    if len(matches) != 1:
        raise ValueError("Use the exact tag of a locally installed model")
    return dict(
        model=model,
        weights=matches[0]["digest"],
        version=ollama.request("version")["version"],
        options=ollama.OPTIONS,
    )


def collect(folder, items, variant, model):
    pin = model_pin(model)
    run.freeze(folder / "model.json", pin)
    client = ollama.Ollama(model)
    cache = {}
    for i, c in enumerate(items):
        path = folder / f"prediction-{i}.json"
        if not path.exists():
            if c.db not in cache:
                cache[c.db] = database.schema(c.db), context(c.db, variant)
            ddl, build = cache[c.db]
            pred = generate(
                client, variant, ddl, c.question, c.reference_time, build(c.question)
            )
            run.freeze(path, dict(key=c.key, **pred))
        if run.read(path)["key"] != c.key:
            raise ValueError("Misaligned prediction")
        print(i + 1, len(items), flush=True)
    if model_pin(model) != pin:
        raise ValueError("Changed model")
    run.freeze(
        folder / "responses.json",
        [digest(folder / f"prediction-{i}.json") for i in range(len(items))],
    )


def measure(folder, items, references, model):
    hashes = run.read(folder / "responses.json")
    outcomes = []
    for i, (c, ref, expected) in enumerate(zip(items, references, hashes, strict=True)):
        path = folder / f"prediction-{i}.json"
        if digest(path) != expected:
            raise ValueError("Changed response")
        pred = run.read(path)
        if pred["model"] != model or pred["key"] != c.key or pred["tier"] != "local":
            raise ValueError("Changed model or question")
        grounded = grounding.apply(c.db, pred)
        outcomes.append(
            dict(
                offset=i,
                answerable=c.gold is not None,
                status=evaluate(c, grounded, ref),
                cm=component_match(c.gold, grounded.get("sql")),
                validation=grounded["grounding"]["status"],
                elapsed_s=pred["elapsed_s"],
                input=pred["usage"]["prompt_eval_count"],
                output=pred["usage"]["eval_count"],
            )
        )
    run.freeze(folder / "outcomes.json", outcomes)
    summary = summarize(outcomes)
    run.freeze(folder / "summary.json", summary)
    print(summary)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("audit", "generate", "score"))
    p.add_argument("--dataset", required=True, choices=SQLITE)
    p.add_argument("--variant", required=True, choices=ARMS)
    p.add_argument("--model", required=True)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    folder = private(args.out)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action != "audit" and not (folder / "config.json").is_file():
            raise ValueError("Audit the sample before generation")
        items, _ = sample_sets.load(args.dataset)
        refs = audit(folder, args.dataset, items)
        config = dict(
            dataset=args.dataset,
            variant=args.variant,
            model=args.model,
            sources={
                str(f.relative_to(run.ROOT)): digest(f)
                for f in [
                    Path(__file__),
                    *sorted((run.ROOT / "healthbench").rglob("*.py")),
                    Path(transfer.__file__),
                    Path(sample_sets.__file__),
                    Path(sample_sets.sample100.__file__),
                ]
            },
            inputs={
                name: digest(folder / name) for name in ("dataset.json", "audit.json")
            },
            selection=digest(sample_sets.STUDY / "samples.json"),
        )
        run.freeze(folder / "config.json", config)
        if args.action == "generate":
            collect(folder, items, args.variant, args.model)
        elif args.action == "score":
            measure(folder, items, refs, args.model)


if __name__ == "__main__":
    main()
