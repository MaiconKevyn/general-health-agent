"""SIHRD9 v3.2: authorized scope, questions and its independent scorer."""

from collections import Counter
from decimal import Decimal
import json
from pathlib import Path

from healthbench.adapters import digest
from healthbench.adapters.duckdb import DuckDB

LEVELS = ("facil", "media", "dificil", "muito_dificil")
# Only these public lookup tables may supply vocabulary.
LOOKUPS = frozenset(
    """
car_int cbor cid cid_manuais complexidade contraceptivos especialidade etnia
instrucao marca_uti municipios nacionalidade procedimentos procedimentos_manuais
raca_cor sexo vincprev
""".split()
)
TABLES = LOOKUPS | {
    "hospital",
    "internacao",
    "internacao_procedimento",
    "tempo",
    "socioeconomico",
}
HASHES = {
    "eval/sihrd9_v32.yaml": "dd470ffce4b25f70fa3da6600f75d9426ab5acc0097ecbe26f8e098b22b0a593",
    "eval/gold_v32.json": "21cb13f5b125db77a9c22b8ea93e99781a40a86a275a75e1e8948a2f6fdb299f",
    "eval/scoring.py": "b47308c94782dcd83202a02946a1ed5e371a7a657432cb11e4c9ad53c6e41360",
    "knowledge/sihrd9.yaml": "f67c740f3384606c98f15e2965af68682f8218e3387e644642eb9a76ca9ec662",
}
ACCEPTED = {"exato", "superset", "series"}


def file(source, name):
    path = Path(source) / name
    if digest(path) != HASHES[name]:
        raise ValueError(f"Input changed: {name}")
    return path


def cases(source):
    import yaml

    rows = yaml.safe_load(file(source, "eval/sihrd9_v32.yaml").read_text())["cases"]
    if len({c["id"] for c in rows}) != 400 or Counter(
        c["difficulty"] for c in rows
    ) != dict.fromkeys(LEVELS, 100):
        raise ValueError("Incomplete v3.2")
    return rows


def dictionary(source):
    import yaml

    return yaml.safe_load(file(source, "knowledge/sihrd9.yaml").read_text())


def database(path, folder, **limits):
    return DuckDB(path, TABLES, LOOKUPS, folder, **limits)


class Judge:
    def __init__(self, source):
        def decode(obj):
            return Decimal(obj["decimal"]) if set(obj) == {"decimal"} else obj

        # The scorer is a verified standalone module of the SIHRD9 project.
        scope = {}
        code = file(source, "eval/scoring.py").read_bytes()
        exec(compile(code, "scoring.py", "exec"), scope)
        self.score = scope["score"]
        gold = file(source, "eval/gold_v32.json").read_text()
        self.gold = json.loads(gold, object_hook=decode)["cases"]
        self.cases = {c["id"]: c for c in cases(source)}

    def __call__(self, key, rows):
        result = self.score(
            self.cases[key], {"action": "sql"}, self.gold[key]["rows"], rows
        )
        return result["match_mode"] if result["result_ok"] else "mismatch"
