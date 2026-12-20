"""Prepare the optional evidence payload without changing the baseline generator."""

from pathlib import Path

from .linker import ValueLinker
from .profiler import DataProfiler


class ContextBuilder:
    def __init__(self, linker: ValueLinker):
        self.linker = linker

    @classmethod
    def from_database(cls, path: Path):
        return cls(ValueLinker(DataProfiler().profile(path)))

    def build(self, question: str, evidence: str | None = None):
        matches = self.linker.resolve(question)
        if not matches:
            return evidence
        payload = {
            "candidate_database_values": [m.model_dump(mode="json") for m in matches]
        }
        if evidence:
            payload["external_evidence"] = evidence
        return payload
