"""Local Ollama transport for the existing agent. No API key or remote fallback."""

import argparse
import json
import time
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace

DEFAULT_MODEL = "qwen2.5-coder:14b-instruct-q4_K_M"
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 1536}


def request(route, data=None):
    # No HTTP proxies or redirects, even when a shell exports a provider endpoint.
    conn = HTTPConnection("127.0.0.1", 11434, timeout=300)
    try:
        body = None if data is None else json.dumps(data).encode()
        conn.request(
            "GET" if body is None else "POST",
            "/api/" + route,
            body,
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Local Ollama /{route} returned HTTP {response.status}")
        result = json.load(response)
        if "error" in result:
            raise RuntimeError(f"Local Ollama /{route} failed")
        return result
    finally:
        conn.close()


def local_model(name):
    info = request("show", {"model": name})
    if (
        info.get("remote_host")
        or info.get("remote_model")
        or not info.get("model_info")
    ):
        raise ValueError("Expected a downloaded local model")
    return info


class Ollama:
    """Expose the small chat completions interface used by the frozen generators."""

    def __init__(self, model=DEFAULT_MODEL):
        local_model(model)
        self.model = model
        self.chat = SimpleNamespace(completions=self)
        self.last = None

    def complete(self, messages, schema=None):
        payload = dict(
            model=self.model,
            messages=messages,
            stream=False,
            options=OPTIONS,
            keep_alive="10m",
        )
        if schema is not None:
            payload["format"] = schema
        start = time.monotonic()
        response = request("chat", payload)
        if not response.get("done") or response["model"] != self.model:
            raise RuntimeError("Incomplete response or unexpected Ollama model")
        usage = {
            k: response.get(k, 0)
            for k in (
                "load_duration",
                "total_duration",
                "prompt_eval_count",
                "prompt_eval_duration",
                "eval_count",
                "eval_duration",
            )
        }
        self.last = dict(
            elapsed_s=round(time.monotonic() - start, 6),
            usage=usage,
            model=self.model,
            finish_reason=response["done_reason"],
            text=response["message"]["content"],
        )
        return self.last

    def create(self, *, model, messages, response_format, store):
        if model != self.model or store or response_format.get("type") != "json_schema":
            raise ValueError("Expected local, structured generation without storage")
        result = self.complete(messages, response_format["json_schema"]["schema"])
        return SimpleNamespace(
            model=self.model,
            service_tier="local",
            id=None,
            usage=SimpleNamespace(model_dump=result["usage"].copy),
            choices=[
                SimpleNamespace(
                    finish_reason=result["finish_reason"],
                    message=SimpleNamespace(content=result["text"]),
                )
            ],
        )


def main():
    from . import ask, d1

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("db", type=Path)
    parser.add_argument("question")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--variant",
        choices=["a", "b", "b1", "b2", "c1", "c2", "c3", "d1"],
        default="d1",
    )
    parser.add_argument("--reference-time")
    args = parser.parse_args()
    client = Ollama(args.model)
    params = (client, args.model, args.db, args.question, args.reference_time)
    result = (
        d1.ask(*params)
        if args.variant == "d1"
        else ask.ask(*params, variant=args.variant)
    )
    print(json.dumps(result, ensure_ascii=False, default=str, indent=2))


if __name__ == "__main__":
    main()
