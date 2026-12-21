"""Prepare private HF inputs with the frozen prompt builders and no network calls."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

from healthbench import (
    agent,
    combined,
    database,
    inference,
    output,
    planning,
    projection,
    ranking,
)
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import qwen_ef, sample_sets, sample_local, sihrd9, transfer
from .variability_generate import private

MODEL = "Qwen/Qwen2.5-Coder-14B-Instruct"
REVISION = "aedcc2d42b622764e023cf882b6652e646b95671"
DATASETS = tuple(sample_sets.sample100.QUOTAS)
BASES = dict(
    a=agent.predict,
    b=agent.predict,
    b1=output.predict,
    b2=planning.predict,
    c1=projection.predict,
    c2=ranking.predict,
    c3=combined.predict,
)


def arms(dataset, matrix):
    if dataset not in DATASETS:
        raise ValueError(dataset)
    prior = {"ef": (), "d1-ef": ("c3",), "all": tuple(BASES)}[matrix]
    return prior + tuple(a for a in qwen_ef.ARMS if a != "f6" or dataset == "sihrd9")


def stamp(data):
    return sha256(
        json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    ).hexdigest()


class Captured(Exception):
    """End the prompt builder at its single completion call."""


def request(arm, dialect, ddl, question, clock, linked):
    def capture(*, model, messages, response_format, store):
        if store or model != "capture":
            raise ValueError("Unexpected client options")
        if dialect == "DuckDB":
            messages[0]["content"] = messages[0]["content"].replace("SQLite", dialect)
        raise Captured(dict(messages=messages, response_format=response_format))

    client = SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(create=capture))
    )
    if dialect not in ("DuckDB", "SQLite") or arm not in (*BASES, *qwen_ef.ARMS):
        raise ValueError("Unexpected variant")
    try:
        if arm.startswith("f"):
            inference.predict(
                client,
                "capture",
                ddl,
                question,
                linked,
                variant=arm if arm in ("f1", "f2") else "f3",
                dialect=dialect,
                reference_time=clock,
            )
        else:
            BASES.get(arm, combined.predict)(
                client, "capture", ddl, question, clock, None if arm == "a" else linked
            )
    except Captured as exc:
        return exc.args[0]
    raise RuntimeError("Missing completion")


def counter(path):
    from jinja2.sandbox import ImmutableSandboxedEnvironment
    from tokenizers import Tokenizer

    config = read(path / "tokenizer_config.json")
    template = ImmutableSandboxedEnvironment(
        trim_blocks=True, lstrip_blocks=True
    ).from_string(config["chat_template"])
    tokenizer = Tokenizer.from_file(str(path / "tokenizer.json"))

    def count(messages):
        prompt = template.render(messages=messages, add_generation_prompt=True)
        return len(tokenizer.encode(prompt, add_special_tokens=False).ids)

    return count


def sqlite_records(name, items, variants):
    for arm in variants:
        cache = {}
        source = "d1" if arm in BASES else arm
        for i, case in enumerate(items):
            if case.db not in cache:
                cache[case.db] = (
                    database.schema(case.db),
                    sample_local.context(case.db, source),
                )
            ddl, build = cache[case.db]
            linked = build(case.question) if arm != "a" else None
            yield (
                arm,
                i,
                request(arm, "SQLite", ddl, case.question, case.reference_time, linked),
            )


def duck_records(args, positions, variants):
    cases = sihrd9.inputs(args.source)
    sihrd9.verify(args.base, args.db)
    expected = (sihrd9.STUDY / "database.sha256").read_text().strip()
    if digest(args.db) != expected:
        raise ValueError("Changed database")
    audit = (args.base / "audit.log").read_text()
    if (
        "400 referências executadas." not in audit
        or "Resultados conferidos com gold_v32.json." not in audit
    ):
        raise ValueError("Missing audit")
    ddl, contexts = qwen_ef.contexts((args.e, args.f, args.f456), args.base, cases)
    jobs = read(args.base / "jobs.json")
    for arm in variants:
        for i, position in enumerate(positions):
            job = (jobs if arm in BASES else contexts[arm])[position]
            if job["question"] != cases[position]["question"]:
                raise ValueError("Changed question")
            yield (
                arm,
                i,
                request(arm, "DuckDB", ddl, job["question"], None, job["evidence"]),
            )


def prepare(args, name, count):
    selected, positions = sample_sets.load(name, args.source)
    variants = arms(name, args.matrix)
    dest = args.out / "requests" / name
    dest.mkdir(parents=True, exist_ok=True)
    if name == "sihrd9":
        records = duck_records(args, positions, variants)
        audited = digest(args.base / "audit.log")
    else:
        audit = args.out / "audit" / name
        audit.mkdir(parents=True, exist_ok=True)
        sample_local.audit(audit, name, selected)
        audited = digest(audit / "audit.json")
        records = sqlite_records(name, selected, variants)
    manifest = []
    for arm, i, body in records:
        n = count(body["messages"])
        # Preserve the order of properties in the schema and the embedded JSON.
        raw = json.dumps(body, ensure_ascii=False, separators=(",", ":"))
        freeze(dest / f"{arm}-{i}.json", dict(payload=raw))
        manifest.append(dict(arm=arm, offset=i, digest=stamp(body), tokens=n))
        if i == 99:
            print(
                name,
                arm,
                len(manifest),
                max(r["tokens"] for r in manifest[-100:]),
                flush=True,
            )
    if {(r["arm"], r["offset"]) for r in manifest} != {
        (a, i) for a in variants for i in range(100)
    }:
        raise ValueError("Missing inputs")
    freeze(
        dest / "manifest.json", dict(audit=audited, positions=positions, items=manifest)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "db", "base", "e", "f", "f456", "out"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--matrix", choices=("d1-ef", "ef", "all"), required=True)
    args = parser.parse_args()
    args.out = private(args.out)
    token = args.out / "tokenizer"
    count = counter(token)
    for name in (*DATASETS[1:], DATASETS[0]):
        prepare(args, name, count)
    freeze(
        args.out / "inputs.json",
        dict(
            matrix=args.matrix,
            selection=digest(sample_sets.STUDY / "samples.json"),
            tokenizer={
                f: digest(token / f)
                for f in ("tokenizer.json", "tokenizer_config.json")
            },
            datasets={
                name: digest(args.out / "requests" / name / "manifest.json")
                for name in DATASETS
            },
            sources={
                str(p.relative_to(ROOT)): digest(p)
                for p in [
                    Path(__file__),
                    Path(sample_local.__file__),
                    Path(sample_sets.__file__),
                    Path(transfer.__file__),
                    Path(qwen_ef.__file__),
                    Path(sihrd9.__file__),
                    *sorted((ROOT / "healthbench").rglob("*.py")),
                ]
            },
        ),
    )


if __name__ == "__main__":
    main()
