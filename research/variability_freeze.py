"""Audit private prediction identities and release only ordinal outcomes and counts."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path

from healthbench.prepare import digest, ROOT
from healthbench.run import read, save
from healthbench.score import estimate_usd
from .semantic import read_inputs
from .transfer import CLOCK
from .variability_generate import BASE, EXTERNAL, PLAN, private, verified
from .variability_score import validate_config
from .variability_tables import (
    DEV,
    EXTERNAL as PRIOR,
    TRANSFER,
    csv_bytes,
    history,
    tables,
)


def validate_prediction(source, record):
    if (
        source["response_id"] != record["response_id"]
        or source["key"] != record["key"]
        or source.get("sql") != record["raw_sql"]
        or source["model"] != "gpt-6-luna"
        or "plan" in source
        or not source["response_id"]
    ):
        raise ValueError("Generation pairing failure")
    trace = record["grounding"]
    a, b = source.get("sql"), record.get("sql")
    if (a != b) != (trace["status"] == "changed") or (a or "").lower() != (
        b or ""
    ).lower():
        raise ValueError("Unexpected transformation")
    if a != b:
        restored = b
        for check in trace["checks"]:
            if check["decision"] == "replaced":
                lft, rgt = check["start"], check["end"]
                restored = restored[:lft] + a[lft:rgt] + restored[rgt:]
        if restored != a:
            raise ValueError("Edit outside checked spans")


def generation_id(local, sql):
    if sql is None:
        return 0
    return local.setdefault(sql, len(local) + 1)


def collect(out):
    stamp = verified()
    if read(out / "scoring.json") != dict(
        preflight=stamp, script=digest(Path(__file__).with_name("variability_score.py"))
    ):
        raise ValueError("Scoring script changed")
    data = read_inputs()
    keys = {x[0].key for x in data}
    for rep in (2, 3):
        folder = out / f"r{rep}"
        validate_config(folder, rep, stamp, keys)
        for name in ("predictions", "scores"):
            if {p.stem for p in (folder / name).glob("*.json")} != keys:
                raise ValueError(f"R{rep} {name} incomplete")
    prior = history()
    output = []
    ids = set()
    hashes = {i: hashlib.sha256() for i in (1, 2, 3)}
    tiers = Counter()
    for case, ordinal, _, _, old, post, _, _ in data:
        db = case.db.stem
        original = prior[db, str(ordinal)]
        name = case.key + ".json"
        raw_map, final_map, effective_map = {}, {}, {}
        for rep in (1, 2, 3):
            if rep == 1:
                base = BASE if db == "mimic_iv" else EXTERNAL
                record = old
                statuses = {
                    k: original[k]
                    for k in ("c3", "d1", "case_c3", "case_d1", "fallback")
                }
            else:
                base = out / f"r{rep}"
                record = read(base / "scores" / name)
                statuses = record["statuses"]
            path = base / "predictions" / name
            signed = digest(path)
            if rep != 1 and signed != record["source_sha256"]:
                raise ValueError("Generation changed after scoring")
            hashes[rep].update((name + " " + signed + "\n").encode())
            source = read(path)
            validate_prediction(source, record)
            uid = source["response_id"]
            if source["key"] != case.key or uid in ids:
                raise ValueError("Misaligned or reused response")
            ids.add(uid)
            price = estimate_usd(source)
            if price is None:
                raise ValueError("No price estimate")
            details = source["usage"]["prompt_tokens_details"]
            tiers[source["tier"]] += 1
            sql = record.get("sql")
            effective = None
            if sql:
                effective = (
                    post(sql) if db == "mimic_iv" else post(sql, current_time=CLOCK)
                )
            output.append(
                dict(
                    dataset=db,
                    ordinal=ordinal,
                    rep=rep,
                    answerable=original["answerable"],
                    family=original["family"],
                    c3=statuses["c3"],
                    d1=statuses["d1"],
                    case_c3=statuses["case_c3"],
                    case_d1=statuses["case_d1"],
                    fallback=statuses["fallback"],
                    validation=record["grounding"]["status"],
                    raw_id=generation_id(raw_map, record["raw_sql"]),
                    d1_id=generation_id(final_map, sql),
                    effective_id=generation_id(effective_map, effective),
                    input=source["usage"]["prompt_tokens"],
                    output=source["usage"]["completion_tokens"],
                    cached=details["cached_tokens"],
                    written=details["cache_write_tokens"],
                    long_write=(details.get("cache_write_tokens_details") or {}).get(
                        "ttl_12h_tokens", 0
                    ),
                    elapsed_s=source["elapsed_s"],
                    usd=f"{price:.9f}",
                )
            )
    info = dict(
        responses=len(output),
        distinct_ids=len(ids),
        model="gpt-6-luna",
        tiers=dict(tiers),
        predictions={f"r{k}": v.hexdigest() for k, v in hashes.items()},
    )
    return csv_bytes(output), info


def export(out, study):
    data, receipt = collect(out)
    files = {"outcomes.csv": data, **tables(data)}
    for name in ("protocol.md", "preflight.sha256", "environment.txt"):
        files[name] = (PLAN / name).read_bytes()
    sources = [
        p
        for d in (DEV, TRANSFER, PRIOR)
        for p in (d / "manifest.json", d / "outcomes.csv")
    ]
    sources.extend(
        [DEV / "trace.csv", *sorted((ROOT / "research").glob("variability_*.py"))]
    )
    receipt["sources"] = {str(path.relative_to(ROOT)): digest(path) for path in sources}
    receipt["files"] = {
        name: hashlib.sha256(blob).hexdigest() for name, blob in files.items()
    }
    study.mkdir(exist_ok=True, parents=True)
    if (study / "manifest.json").exists():
        raise ValueError("Use a new export folder")
    for name, blob in files.items():
        path = study / name
        if path.exists():
            if path.read_bytes() != blob:
                raise ValueError("Refusing to replace " + name)
        else:
            path.write_bytes(blob)
    save(study / "manifest.json", receipt)
    print("Verified and exported", receipt["distinct_ids"], "distinct responses")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--study", type=Path, required=True)
    a = p.parse_args()
    export(private(a.out), a.study)
