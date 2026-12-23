"""Optional post-generation Component Matching using pinned DATASUSAnalytics sources."""

import hashlib
import subprocess
import sys
from functools import cache
from importlib.metadata import version
from types import ModuleType

from .datasets import RAW

REVISION = "c70858c879741760e0f32c3a7508a92876a628f1"
BASE = f"https://raw.githubusercontent.com/DAVINTLAB/DATASUSAnalytics/{REVISION}/agent/evaluation/metrics"
DIRECTORY = RAW / "cm-davint" / REVISION
HASHES = {
    "base_metrics": "cd4376fefc641afb620cddd1a6415a8b94741d22773bdef86279118acabd8087",
    "improved_sql_parser": "53bf1b00e531187e17e11548eec033892620eb722336114c7b33fe9029fa02b1",
    "component_matching": "6de41ad23d8c532f494130b7d6d0258263fe82445b068a3a1b6d1be6a3ec7ff3",
}


def sources(download=False):
    files = {}
    for name, expected in HASHES.items():
        path = DIRECTORY / f"{name}.py"
        if download and not path.exists():
            data = subprocess.check_output(
                ["curl", "-fsSL", "--retry", "3", f"{BASE}/{path.name}"]
            )
        else:
            data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected evaluator source: {path.name}")
        files[name] = data
        if download and not path.exists():
            DIRECTORY.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
    return files


@cache
def evaluator():
    # Import only the three verified files, without the upstream DB executor or __init__.
    if version("sqlparse") != "0.6.1":
        raise ValueError("CM-DAVINT v1 requires sqlparse==0.6.1")
    namespace = "_healthbench_davint"
    package = ModuleType(namespace)
    package.__path__ = []
    sys.modules[namespace] = package
    for name, data in sources().items():
        module = ModuleType(f"{namespace}.{name}")
        module.__package__ = namespace
        sys.modules[module.__name__] = module
        setattr(package, name, module)
        exec(compile(data, f"{name}.py", "exec"), module.__dict__)
    return (
        package.component_matching.ComponentMatchingMetric(),
        package.base_metrics.EvaluationContext,
    )


def component_match(gold: str | None, sql: str | None) -> float | None:
    """Continuous score in [0, 1]. Unanswerable items have no target."""
    if gold is None:
        return None
    if not gold.strip():
        raise ValueError("Empty reference")
    if sql is None or not sql.strip():
        return 0.0
    metric, context = evaluator()
    result = metric.evaluate(context("", "", gold, sql))
    if result.error_message or not 0 <= result.score <= 1 + 1e-12:
        raise ValueError("CM scoring failed")
    return min(1.0, result.score)


if __name__ == "__main__":
    sources(download=True)
    evaluator()
    print(f"Verified CM-DAVINT v1 ({REVISION})")
