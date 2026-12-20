"""Apply frozen D.1 and its matched NOCASE control offline to external C.3 outputs."""

import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from healthbench.grounding import apply
from healthbench.prepare import ROOT, digest
from healthbench.run import read, save, freeze
from .d1_control import nocase
from .d1_tables import read_rows
from .transfer import CLOCK, RUN, STUDY, load, validated, scorer
from .transfer_freeze import verify_config
from .transfer_score import gold_index, score
from .transfer_tables import verify

PLAN = ROOT / "experiments/2026-12-19-d1-transfer"
OUT = ROOT / "runs/d1-transfer-2026-12-19"


def normalized(sql, checks, post, control=False):
    """Preserve only eligible ASCII case in sensitivity mode; prove round trip."""
    original = nocase(sql, checks) if control else sql
    if original is None:
        return None, None, False
    primary = post(original, current_time=CLOCK)
    if not checks:
        return primary, primary, False
    masked = sql
    tokens = []
    for i, (a, b) in enumerate(
        sorted({(r["start"], r["end"]) for r in checks}, reverse=True)
    ):
        token = f"'__hb_literal_{i}__'"
        value = sql[a:b]
        if token in sql.lower() or not value.startswith("'") or not value.endswith("'"):
            return primary, primary, True
        tokens.append((token, value))
        masked = (
            masked[:a] + token + (" COLLATE NOCASE" if control else "") + masked[b:]
        )
    restored = lower = post(masked, current_time=CLOCK)
    for token, value in tokens:
        if lower.count(token) != 1:
            return primary, primary, True
        lower = lower.replace(token, value.lower())
        ascii_case = "".join(ch if ch.isascii() else ch.lower() for ch in value)
        restored = restored.replace(token, ascii_case)
    if lower != primary or restored.lower() != primary:
        return primary, primary, True
    return primary, restored, False


def sources(items):
    verify()
    run = read(STUDY / "manifest.json")["runs"]["c3"]
    if verify_config("c3", items) != run["config"]:
        raise ValueError("Configuration drift")
    records = [
        r
        for r in read_rows((STUDY / "outcomes.csv").read_bytes())
        if r["variant"] == "c3"
    ]
    folder = RUN / "c3/predictions"
    ids = set()
    signed = hashlib.sha256()
    result = {}
    for c, row in zip(items, records, strict=True):
        path = folder / (c.key + ".json")
        pred = read(path)
        if (
            (c.dataset, c.id, c.key) != (row["dataset"], row["ordinal"], pred["key"])
            or not pred["response_id"]
            or pred["response_id"] in ids
        ):
            raise ValueError("Misaligned or duplicate")
        ids.add(pred["response_id"])
        signed.update((path.name + " " + digest(path) + "\n").encode())
        result[c.key] = (pred, row)
    if signed.hexdigest() != run["predictions"]:
        raise ValueError("Generation drift")
    return result


def identity(sql, current_time):
    return sql


def evaluate(c, source, record, ref, post, process):
    pred, historical = source
    checks = record["grounding"]["checks"]
    if (
        record["raw_sql"] != pred.get("sql")
        or pred["response_id"] != record["response_id"]
    ):
        raise ValueError("Checkpoint mismatch")
    forms = {}
    fallback = []
    for v, sql in (
        ("c3", pred.get("sql")),
        ("d1", record.get("sql")),
        ("nocase", pred.get("sql")),
    ):
        first, second, skipped = normalized(sql, checks, post, v == "nocase")
        forms[v] = first
        forms["case_" + v] = second
        if skipped:
            fallback.append(v)
    cache = {forms["c3"]: (historical["status"], historical["full_match"])}
    row = dict(dataset=c.dataset, ordinal=c.id, fallback=",".join(fallback))
    for v, sql in forms.items():
        if sql not in cache:
            status, full = score(c, dict(pred, sql=sql), ref, identity, process)
            cache[sql] = (status, str(int(full)))
        row[v], row[v + "_full"] = cache[sql]
        row[v + "_id"] = list(cache).index(sql)
    return row


def run(out):
    for line in (PLAN / "preflight.sha256").read_text().splitlines():
        sha, path = line.split(maxsplit=1)
        if digest(ROOT / path) != sha:
            raise ValueError(path)
    out.mkdir(parents=True, exist_ok=True, mode=0o700)
    freeze(out / "plan.json", dict(plan=digest(PLAN / "preflight.sha256")))
    items, _ = load()
    audit = validated(items)
    src = sources(items)
    post, process = scorer()
    print("Source and audit verified", len(items), flush=True)
    for part in ("validated", "scores"):
        (out / part).mkdir(exist_ok=True)
    with ThreadPoolExecutor(10) as pool:
        gold = gold_index(items, audit, post, process, pool)
        print("References replayed", sum(bool(x) for x in gold.values()), flush=True)
        jobs = {}
        # Mutate no upstream run. Keep the validation stage serial.
        for i, c in enumerate(items, 1):
            target = out / "validated" / (c.key + ".json")
            result = out / "scores" / target.name
            if not target.exists():
                save(target, apply(c.db, src[c.key][0]))
            if result.exists():
                continue
            if i % 500 == 0:
                print("Validated", i, flush=True)
            jobs[
                pool.submit(
                    evaluate, c, src[c.key], read(target), gold[c.key], post, process
                )
            ] = result
        for i, job in enumerate(as_completed(jobs), 1):
            save(jobs[job], job.result())
            if i % 250 == 0 or i == len(jobs):
                print("Scored", i, "/", len(jobs), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    run(parser.parse_args().out)
