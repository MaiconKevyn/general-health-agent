"""Paired G.1 run. The generator never receives the evaluator or reference rows."""

import argparse
import fcntl
import hashlib
import json
from pathlib import Path

from healthbench import agent, ollama
from healthbench.prepare import ROOT, digest
from healthbench.run import freeze, read
from . import qwen400 as base
from . import qwen_pilot as pilot
from . import sihrd9 as sih
from .variability_generate import private

STUDY = ROOT / "experiments/2026-12-20-g1"
VERSION = "0.40.24"


def settings(out, db):
    cfg = base.config(out, db)
    return dict(
        **cfg,
        study=digest(STUDY / "protocol.md"),
        runner=digest(Path(__file__)),
        version=VERSION,
    )


def local_client():
    pilot.check_model()
    if ollama.request("version")["version"] != VERSION:
        raise ValueError("Ollama version mismatch")
    return ollama.Ollama(pilot.MODEL)


def request(client, messages, path):
    fingerprint = hashlib.sha256(
        json.dumps(messages, sort_keys=True).encode()
    ).hexdigest()
    if not path.exists():
        pilot.check_model()
        response = client.complete(messages, agent.FORMAT["json_schema"]["schema"])
        freeze(path, dict(**response, prompt_hash=fingerprint))
    response = read(path)
    if response["model"] != pilot.MODEL or response["prompt_hash"] != fingerprint:
        raise ValueError("Mismatched response")
    return dict(**response, **pilot.decode("c3", response))


def inputs(out, cases):
    data = read(out / "jobs.json")
    if [j["question"] for j in data["jobs"]] != [c["question"] for c in cases]:
        raise ValueError("Misaligned questions")
    return [pilot.prompt("c3", data["ddl"], **job) for job in data["jobs"]]


def receipt(folder):
    return {p.name: digest(p) for p in sorted(folder.glob("*.json"))}


def initial(out, cases, cfg):
    client = local_client()
    freeze(out / "initial.json", cfg)
    folder = out / "initial"
    folder.mkdir(exist_ok=True)
    prompts = inputs(out, cases)
    for step, i in enumerate(base.schedule(cases), 1):
        record = request(client, prompts[i], folder / f"{i}.json")
        print(step, record["finish_reason"], record["elapsed_s"], flush=True)
    pilot.check_model()
    freeze(out / "first_hashes.json", receipt(folder))


def verify_first(out, cases, cfg):
    files = receipt(out / "initial")
    if (
        read(out / "initial.json") != cfg
        or set(files) != {f"{i}.json" for i in range(len(cases))}
        or files != read(out / "first_hashes.json")
    ):
        raise ValueError("Incomplete or changed first generation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "initial", "repair", "score"))
    for k in ("out", "source", "db"):
        parser.add_argument("--" + k, type=Path, required=True)
    args = parser.parse_args()
    out = private(args.out)
    with (out / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cases = sih.inputs(args.source)
        if args.action == "prepare":
            return base.prepare(out, args.db, cases)
        cfg = settings(out, args.db)
        if args.action == "initial":
            return initial(out, cases, cfg)
        verify_first(out, cases, cfg)
        from . import g1_repair

        if args.action == "repair":
            return g1_repair.repair(out, args.db, cases)
        from .g1_score import score

        score(out, args.db, args.source, cases)


if __name__ == "__main__":
    main()
