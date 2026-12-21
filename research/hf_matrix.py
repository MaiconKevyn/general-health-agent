"""Resumable artifacts and offline evaluation for fixed cross-model samples."""

import argparse
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import random
import re

from healthbench import grounding, planning
from healthbench.cm import component_match
from healthbench.prepare import digest, ROOT
from healthbench.run import freeze, read, save
from . import hf_samples as data, sample_local, sample_sets, sihrd9, sihrd9_score as sih
from .discovery_score import connection
from .tables import csv_bytes
from .variability_generate import private

IMAGE = "vllm/vllm-openai:v0.11.2"
MAX_OUTPUT = 1536
SLOTS = 8


@dataclass(frozen=True)
class Item:
    dataset: str
    arm: str
    offset: int
    digest: str
    tokens: int

    def path(self, root):
        return root / self.dataset / f"{self.arm}-{self.offset}.json"

    def payload(self, root):
        body = json.loads(read(self.path(root / "requests"))["payload"])
        if data.stamp(body) != self.digest or set(body) != {
            "messages",
            "response_format",
        }:
            raise ValueError("Changed prompt or schema")
        system, user = body["messages"]
        if (system["role"], user["role"]) != ("system", "user"):
            raise ValueError("Unexpected messages")
        fields = set(json.loads(user["content"]))
        if (
            not {"schema", "question"}
            <= fields
            <= {"schema", "question", "reference_time", "evidence"}
        ):
            raise ValueError("Unexpected generation fields")
        return body


def schedule(root):
    record = read(root / "inputs.json")
    if digest(sample_sets.STUDY / "samples.json") != record["selection"]:
        raise ValueError("Selection changed")
    for path, expected in record["sources"].items():
        if digest(ROOT / path) != expected:
            raise ValueError("Changed input builder")
    for name, expected in record["tokenizer"].items():
        if digest(root / "tokenizer" / name) != expected:
            raise ValueError("Changed tokenizer")
    slots = [[] for _ in range(100)]
    for name in data.DATASETS:
        path = root / "requests" / name / "manifest.json"
        if digest(path) != record["datasets"][name]:
            raise ValueError("Changed manifest")
        rows = read(path)["items"]
        expected = {
            (arm, i) for arm in data.arms(name, record["matrix"]) for i in range(100)
        }
        if (
            len(rows) != len(expected)
            or {(r["arm"], r["offset"]) for r in rows} != expected
        ):
            raise ValueError("Incomplete matrix")
        for row in rows:
            slots[row["offset"]].append(Item(name, **row))
    rng = random.Random(20261221)
    return [x for slot in slots for x in rng.sample(slot, len(slot))]


def model_folder(root, model, revision, context):
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", model) or not re.fullmatch(
        "[0-9a-f]{40}", revision
    ):
        raise ValueError("Use a Hub model and a full revision")
    return root / "models" / f"{model.replace('/', '--')}-{revision}-{context}"


def configure(root, items, model, revision, context):
    if max(x.tokens for x in items) + MAX_OUTPUT > context:
        raise ValueError("Insufficient context, never truncate prompts")
    folder = model_folder(root, model, revision, context)
    folder.mkdir(parents=True, exist_ok=True)
    cfg = dict(
        model=model,
        revision=revision,
        context=context,
        inputs=digest(root / "inputs.json"),
        image=IMAGE,
        dtype="bfloat16",
        temperature=0,
        seed=42,
        max_tokens=MAX_OUTPUT,
        slots=SLOTS,
        prefix_caching=False,
        protocol="hf-v1",
        size=len(items),
        code={
            p.name: digest(p)
            for p in (
                Path(__file__),
                Path(__file__).with_name("hf_job.py"),
                Path(sih.__file__),
            )
        },
    )
    freeze(folder / "config.json", cfg)
    for sub in ("responses", "scores"):
        for name in data.DATASETS:
            (folder / sub / name).mkdir(parents=True, exist_ok=True)
    return folder


def predict(reply, body, elapsed):
    (choice,) = reply["choices"]
    finish = choice["finish_reason"]
    usage = {
        key: int(reply["usage"][key]) for key in ("prompt_tokens", "completion_tokens")
    }
    if usage["prompt_tokens"] <= 0 or not 0 <= usage["completion_tokens"] <= MAX_OUTPUT:
        raise ValueError("Unexpected usage")
    pred = dict(
        elapsed_s=elapsed, usage=usage, model=reply["model"], tier="hf", stop=finish
    )
    contract = body["response_format"]["json_schema"]
    try:
        obj = json.loads(choice["message"]["content"])
        if (
            finish != "stop"
            or not isinstance(obj, dict)
            or set(obj) != set(contract["schema"]["required"])
        ):
            raise ValueError
        if "plan" in obj:
            planning.PlannedQuery.model_validate(obj)
        elif any(
            v is not None and (not isinstance(v, str) or not v.strip())
            for v in obj.values()
        ):
            raise ValueError
        return dict(pred, sql=obj.pop("sql"), details=obj)
    except (ValueError, TypeError):
        return dict(pred, invalid=True)


def checkpoint(folder, item, kind):
    path = item.path(folder / kind)
    if not path.exists():
        return None
    row = read(path)
    if (
        row["item"] != vars(item)
        or row["config"] != digest(folder / "config.json")
        or row["hash"] != data.stamp(row["value"])
    ):
        raise ValueError("Misaligned checkpoint")
    if kind == "scores" and row["response"] != digest(item.path(folder / "responses")):
        raise ValueError("Changed prediction")
    return row["value"]


def persist(folder, item, kind, value):
    # Canonicalize before hashing because freeze writes sorted keys.
    value = json.loads(json.dumps(value, sort_keys=True))
    row = dict(
        item=vars(item),
        config=digest(folder / "config.json"),
        value=value,
        hash=data.stamp(value),
    )
    if kind == "scores":
        row["response"] = digest(item.path(folder / "responses"))
    freeze(item.path(folder / kind), row)


def report(folder, items):
    cfg = read(folder / "config.json")
    counts = Counter()
    scored = Counter()
    total = Counter()
    groups = {}
    paired = {}
    costs = {}
    for x in items:
        key = x.dataset, x.arm
        total[key] += 1
        pred = checkpoint(folder, x, "responses")
        if pred is not None:
            counts[key] += 1
            cost = costs.setdefault(key, Counter())
            cost.update(pred["usage"])
            cost["elapsed_s"] += pred["elapsed_s"]
            cost["truncated"] += pred["stop"] == "length"
        value = checkpoint(folder, x, "scores")
        if value is not None:
            scored[key] += 1
            for arm, entry in value.items():
                groups.setdefault((x.dataset, arm), []).append(entry)
                if entry["status"] == "correct_sql":
                    paired.setdefault((x.dataset, arm), set()).add(x.offset)
    summary = []
    for (name, arm), n in total.items():
        for label in ("c3", "d1") if arm == "c3" else (arm,):
            results = groups.get((name, label), [])
            complete = len(results) == n
            details = sample_local.summarize(results) if complete else {}
            details.pop("n", None)
            if complete and len(groups.get((name, "d1"), [])) == n:
                base = paired.get((name, "d1"), set())
                current = paired.get((name, label), set())
                details.update(gains=len(current - base), losses=len(base - current))
            if label == arm:
                details.update(costs.get((name, arm), {}))
            summary.append(
                dict(
                    model=cfg["model"],
                    revision=cfg["revision"],
                    context=cfg["context"],
                    dataset=name,
                    arm=label,
                    source=arm,
                    n=n,
                    generated=counts[name, arm],
                    scored=len(results),
                    **details,
                )
            )
    return dict(
        total=len(items),
        generated=counts.total(),
        scored=scored.total(),
        matrix=summary,
    )


def export(folder, items):
    result = report(folder, items)
    save(folder / "progress.json", result)
    columns = "model revision context dataset arm source n generated scored answerable accepted ex_pct cm_pct missed unanswerable correct_abstentions attempts invalid gains losses prompt_tokens completion_tokens elapsed_s truncated".split()
    rows = [{k: r.get(k, "") for k in columns} for r in result["matrix"]]
    tmp = folder / "matrix.tmp"
    tmp.write_bytes(csv_bytes(rows))
    tmp.replace(folder / "matrix.csv")
    # Serialize snapshots across models without touching any other model's files.
    models = folder.parent
    with (models / ".summary.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        merged = []
        for path in sorted(models.glob("*/progress.json")):
            if (
                read(path.parent / "config.json")["inputs"]
                != read(folder / "config.json")["inputs"]
            ):
                continue
            merged.extend(
                {k: r.get(k, "") for k in columns} for r in read(path)["matrix"]
            )
        tmp = models / "comparison.tmp"
        tmp.write_bytes(csv_bytes(merged))
        tmp.replace(models / "comparison.csv")
    print(
        result["generated"],
        "generated,",
        result["scored"],
        "scored of",
        result["total"],
        flush=True,
    )


def measure(args, folder, items):
    for name in data.DATASETS:
        selected, indices = sample_sets.load(name, args.source)
        manifest = read(args.out / "requests" / name / "manifest.json")
        if manifest["positions"] != indices:
            raise ValueError("Changed order")
        duck = name == "sihrd9"
        if duck:
            sihrd9.verify(args.base, args.db)
            audit = args.base / "audit.log"
            references = json.loads(
                (args.source / "eval/gold_v32.json").read_text(), object_hook=sih.decode
            )["cases"]
            judge = sih.evaluator(args.source)
        else:
            audit = args.out / "audit" / name / "audit.json"
            refs = sample_local.audit(audit.parent, name, selected)
        if digest(audit) != manifest["audit"]:
            raise ValueError("Changed reference audit")
        with connection(args.db, folder) if duck else nullcontext() as conn:
            if duck:
                sih.resources(conn)
            for x in items:
                if x.dataset != name or checkpoint(folder, x, "scores") is not None:
                    continue
                pred = checkpoint(folder, x, "responses")
                if pred is None:
                    continue
                c = selected[x.offset]
                result = {}
                for arm in ("c3", "d1") if x.arm == "c3" else (x.arm,):
                    validated = arm not in data.BASES
                    p = (
                        grounding.apply(
                            args.base / "catalog.sqlite" if duck else c.db, pred
                        )
                        if validated
                        else pred
                    )
                    sql = p.get("sql")
                    if duck:
                        outcome = sih.evaluate(
                            conn,
                            judge,
                            c,
                            references[c["id"]]["rows"],
                            sql,
                            p.get("invalid", False),
                            series=True,
                        )
                        mode = outcome["status"]
                        status = (
                            "correct_sql"
                            if mode in sih.ACCEPTED
                            else ("missed" if mode == "abstained" else mode)
                        )
                        cm = outcome["cm"]
                    else:
                        status = mode = sample_local.evaluate(c, p, refs[x.offset])
                        cm = component_match(c.gold, sql)
                    result[arm] = dict(
                        answerable=duck or c.gold is not None,
                        status=status,
                        mode=mode,
                        cm=cm,
                        validation=p["grounding"]["status"] if validated else "none",
                    )
                persist(folder, x, "scores", result)
        export(folder, items)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("init", "status", "score"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", default=data.MODEL)
    parser.add_argument("--revision", default=data.REVISION)
    parser.add_argument("--context", type=int, required=True)
    for key in ("base", "source", "db"):
        parser.add_argument("--" + key, type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    args.out = private(args.out)
    items = schedule(args.out)
    folder = model_folder(args.out, args.model, args.revision, args.context)
    if args.action != "init" and not (folder / "config.json").is_file():
        parser.error("Initialize this model first")
    if args.action == "score" and not all((args.base, args.source, args.db)):
        parser.error("Scoring needs --source, --db and --base")
    if args.action == "init":
        for x in items:
            x.payload(args.out)
    if args.action == "status":
        print({k: v for k, v in report(folder, items).items() if k != "matrix"})
        return
    folder = configure(args.out, items, args.model, args.revision, args.context)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.action == "score":
            measure(args, folder, items)
        export(folder, items)


if __name__ == "__main__":
    main()
