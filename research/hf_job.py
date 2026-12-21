"""One authorized private L40S Job per invocation. Never upload a database or labels."""

import argparse
import concurrent.futures as pool
from decimal import Decimal
import fcntl
import os
from pathlib import Path
import time

from healthbench.run import freeze, read, save
from . import hf_matrix as matrix
from .variability_generate import private

HOURLY = Decimal("1.81")
TERMINAL = {"COMPLETED", "CANCELED", "ERROR", "DELETED", "TIMEOUT", "FAILED"}


def minutes(budget):
    if not budget.is_finite() or budget <= 0:
        raise ValueError("Invalid budget")
    # Leave a spare minute for rounding both the GPU and the private port.
    result = int(budget * 60 / HOURLY) - 1
    if result < 5:
        raise ValueError("Insufficient budget to load a model")
    return result


def server(config):
    return [
        "python3",
        "-m",
        "vllm.entrypoints.openai.api_server",
        "--model",
        config["model"],
        "--revision",
        config["revision"],
        "--tokenizer-revision",
        config["revision"],
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
        "--max-model-len",
        str(config["context"]),
        "--max-num-seqs",
        str(config["slots"]),
        "--dtype",
        config["dtype"],
        "--seed",
        str(config["seed"]),
        "--no-enable-prefix-caching",
        "--no-enable-log-requests",
        "--disable-uvicorn-access-log",
        "--generation-config",
        "vllm",
    ]


def ready(api, job, client, model):
    import httpx

    url = f"https://{job.id}--8000.hf.jobs"
    while True:
        info = api.inspect_job(job_id=job.id)
        if info.durations and (info.durations.running_secs or 0) > 900:
            raise TimeoutError("Server readiness deadline")
        if info.status.stage in TERMINAL:
            raise RuntimeError("Job terminated before inference")
        if info.status.stage == "RUNNING":
            if not info.status.expose_urls:
                time.sleep(5)
                continue
            if url not in info.status.expose_urls:
                raise ValueError("Private endpoint URL missing or changed")
            try:
                r = client.get(url + "/v1/models", timeout=15)
                if r.status_code == 200:
                    if [m["id"] for m in r.json()["data"]] != [model]:
                        raise ValueError("Unexpected served model")
                    return url, info.durations.running_secs
                if r.status_code in (401, 403):
                    raise PermissionError("Job read access required")
            except (OSError, httpx.TransportError):
                pass
        time.sleep(5)


def complete(client, url, root, folder, config, item):
    body = item.payload(root)
    start = time.monotonic()
    r = client.post(
        url + "/v1/chat/completions",
        json=dict(
            **body,
            model=config["model"],
            temperature=config["temperature"],
            seed=config["seed"],
            max_tokens=config["max_tokens"],
            stream=False,
        ),
    )
    if r.status_code != 200:
        raise RuntimeError(
            f"HTTP {r.status_code}, not scored. Resume missing items only."
        )
    pred = matrix.predict(r.json(), body, round(time.monotonic() - start, 5))
    if (
        pred["model"] != config["model"]
        or pred["usage"]["prompt_tokens"] != item.tokens
    ):
        raise ValueError("Model or token count differs from local preflight")
    matrix.persist(folder, item, "responses", pred)


def collect(folder, items, pending, send, deadline):
    # Probe a single real request before the parallel queue. No extra generation.
    todo = iter(pending)
    if time.monotonic() >= deadline:
        return
    send(next(todo))
    done = len(items) - len(pending) + 1
    with pool.ThreadPoolExecutor(matrix.SLOTS) as workers:
        active = set()
        while True:
            while time.monotonic() < deadline and len(active) < matrix.SLOTS:
                item = next(todo, None)
                if item is None:
                    break
                active.add(workers.submit(send, item))
            if not active:
                break
            finished, active = pool.wait(active, return_when=pool.FIRST_COMPLETED)
            for task in finished:
                task.result()
                done += 1
                if done % 25 == 0:
                    matrix.export(folder, items)


def run(args, folder, items):
    import httpx
    from huggingface_hub import HfApi, get_token

    cfg = read(folder / "config.json")
    pending = [x for x in items if matrix.checkpoint(folder, x, "responses") is None]
    if not pending:
        print("All responses already saved")
        return
    for x in pending:
        x.payload(args.out)
    token = get_token()
    if not token:
        raise PermissionError(
            "Authenticate the local CLI with hf auth login before provisioning"
        )
    api = HfApi(endpoint="https://huggingface.co", token=token)
    if api.whoami()["name"] != args.account:
        raise PermissionError("Unexpected HF account")
    jobs = folder / "jobs"
    jobs.mkdir(exist_ok=True)
    for path in jobs.glob("*.json"):
        if api.inspect_job(job_id=path.stem).status.stage not in TERMINAL:
            raise RuntimeError("A previous job is still active")
    limit = minutes(args.max_usd)
    job = api.run_job(
        image=cfg["image"],
        command=server(cfg),
        flavor="l40sx1",
        expose=[8000],
        env={"VLLM_NO_USAGE_STATS": "1", "HF_HUB_DISABLE_TELEMETRY": "1"},
        timeout=f"{limit}m",
        name="text-to-sql-sample",
    )
    try:
        print("Job", job.id, "maximum minutes", limit, flush=True)
        freeze(
            jobs / f"{job.id}.json",
            dict(
                budget=str(args.max_usd),
                limit=limit,
                hourly=str(HOURLY),
                pending=len(pending),
                created=job.created_at.isoformat(),
            ),
        )
        with httpx.Client(
            headers={"Authorization": "Bearer " + token},
            trust_env=False,
            follow_redirects=False,
            timeout=300,
        ) as client:
            url, elapsed = ready(api, job, client, cfg["model"])
            if elapsed is None:
                raise RuntimeError("Missing billed duration")
            deadline = time.monotonic() + limit * 60 - elapsed - 60
            collect(
                folder,
                items,
                pending,
                lambda x: complete(client, url, args.out, folder, cfg, x),
                deadline,
            )
    finally:
        try:
            api.cancel_job(job_id=job.id)
        finally:
            matrix.export(folder, items)
            info = api.inspect_job(job_id=job.id)
            save(
                jobs / f"{job.id}.end",
                dict(stage=info.status.stage, running=info.durations.running_secs),
            )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--account", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--context", required=True, type=int)
    p.add_argument("--max-usd", required=True, type=Decimal)
    p.add_argument("--allow-private-prompts", action="store_true", required=True)
    args = p.parse_args()
    os.umask(0o077)
    args.out = private(args.out)
    items = matrix.schedule(args.out)
    folder = matrix.model_folder(args.out, args.model, args.revision, args.context)
    if not (folder / "config.json").is_file():
        p.error("Use research.hf_matrix init before generation")
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        matrix.configure(args.out, items, args.model, args.revision, args.context)
        run(args, folder, items)


if __name__ == "__main__":
    main()
