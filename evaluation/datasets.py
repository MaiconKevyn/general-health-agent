"""Download and load the pinned public datasets, always in evaluation order."""

import argparse
from collections import Counter
import csv
from dataclasses import dataclass
from hashlib import sha256
import importlib.util
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import ModuleType
import zipfile

import gdown
from healthbench.adapters import digest
from . import sihrd9

ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data/raw"

EHR = RAW / "ehrsql/data/mimic_iv"

BIRD = RAW / "minidev/MINIDEV/dev_databases"

SPIDER = RAW / "spider_data"

EHR22 = RAW / "ehrsql22"
CLOCK = "2105-12-31 23:59:00"
REPOS = {
    "ehrsql": ("glee4810/ehrsql-2024", "f9e1aa02160d39e3f8df52bf5c69c5cf2e472499"),
    "suite": ("taoyds/test-suite-sql-eval", "e97acc546ecbee8fa27fa8dbf025ef61493a876c"),
}

FILES = {
    "spider.zip": (
        "1403EGqzIDoHMdQF4c9Bkyl7dZLZ5Wt6J",
        "00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b",
    ),
    "bird.zip": (
        "13VLWIwpw5E3d5DUkMvzw7hvHE67a4XkG",
        "aeb211c0e39010bbdae3838bb5e8bd27dc446ed77495b1709f85ccc9bf67f2be",
    ),
    "bird.jsonl": (
        "https://huggingface.co/datasets/birdsql/bird_mini_dev/resolve/5b256b5a9c17478f06ed6912612e9a14d17065c8/data/mini_dev_sqlite.jsonl",
        "926af2a0d1b47e5d0d15a7aa8a34d4721007f4550a881555b6a89496b54a2606",
    ),
}

VERSION = "01241a3c55bda895561c76923251ea2421d2e892"

DRIVE = {
    "eicu": "1JG9DUdeJeuIXShK6DdEJ61NEyPiaGEKZ",
    "mimic_iii": "17FkHhaQrmSz5-W2b7WEy90duKfvjBn5x",
}

EHR22_FILES = {
    "eicu.sqlite": "603463940a791912f9c552c31d65eace0657dbc5fe576ff0730b458d140f6f3e",
    "mimic_iii.sqlite": "a5d6041a3f6e9d09de7236d763d459b3480de3a10ef058812ab709a9743b908a",
    "dataset/ehrsql/eicu/test.json": "64dae91d50ab88140b10e994cb0f690286e8b62272101f9d911e75a588e757fa",
    "dataset/ehrsql/mimic_iii/test.json": "fdf73447c55a18c0ea201d8a19cdf645539715add49046d41fa394d3acfe51f3",
    "evaluate.py": "564ee38626c07d2dcbdad7f6d61b4f2bf77f43adbba3bae79bb7fcf57254b4c1",
}

NAMES = ("ehrsql", "eicu", "mimic_iii", "sihrd9", "spider", "bird")
HEALTH = NAMES[:4]


def check_repos():
    for name, (_, revision) in REPOS.items():

        def git(*args, name=name):
            return subprocess.check_output(
                ["git", *args], cwd=RAW / name, text=True
            ).strip()

        if git("rev-parse", "HEAD") != revision or git(
            "status", "--porcelain", "--untracked-files=no"
        ):
            raise RuntimeError(f"Unexpected revision or changes in {name}")


def extract(file, paths):
    with zipfile.ZipFile(RAW / file) as archive:
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            with (
                archive.open(path.relative_to(RAW).as_posix()) as src,
                tmp.open("wb") as out,
            ):
                shutil.copyfileobj(src, out, 1024 * 1024)
            tmp.replace(path)


def prepare():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (repo, rev) in REPOS.items():
        target = RAW / name
        if not target.exists():
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            subprocess.run(
                ["git", "fetch", "--depth=1", f"https://github.com/{repo}.git", rev],
                cwd=target,
                check=True,
            )
            subprocess.run(["git", "checkout", "--detach", rev], cwd=target, check=True)
    check_repos()
    for name, (source, expected) in FILES.items():
        path = RAW / name
        if not path.exists():
            tmp = str(path) + ".download"
            if source.startswith("https://"):
                subprocess.run(
                    ["curl", "-fsSL", "--retry", "3", source, "-o", tmp], check=True
                )
            else:
                gdown.download(id=source, output=tmp, use_cookies=False)
            Path(tmp).replace(path)
        if digest(path) != expected:
            raise ValueError(f"Checksum mismatch for {path}")
    extract("spider.zip", [SPIDER / "dev.json", SPIDER / "dev_gold.sql"])
    names = {q["db_id"] for q in json.loads((SPIDER / "dev.json").read_text())}
    extract("spider.zip", [SPIDER / "database" / db / f"{db}.sqlite" for db in names])
    names = {
        json.loads(q)["db_id"] for q in (RAW / "bird.jsonl").read_text().splitlines()
    }
    extract("bird.zip", [BIRD / db / f"{db}.sqlite" for db in names])
    for file, expected in EHR22_FILES.items():
        path = EHR22 / file
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            url = f"https://raw.githubusercontent.com/glee4810/EHRSQL/{VERSION}/{file}"
            if path.suffix == ".sqlite":
                url = f"https://drive.usercontent.google.com/download?id={DRIVE[path.stem]}&export=download&confirm=t"
            tmp = path.with_suffix(".download")
            subprocess.run(
                ["curl", "-fsSL", "--retry", "3", url, "-o", str(tmp)], check=True
            )
            if digest(tmp) != expected:
                raise ValueError(file)
            tmp.replace(path)
    print("Datasets ready.")


@dataclass(frozen=True)
class Case:
    dataset: str
    id: str
    db: Path
    question: str
    gold: str | None
    reference_time: str | None = None
    evidence: str | None = None
    difficulty: str | None = None
    answer: str | None = None

    @property
    def key(self):
        return f"{self.dataset}-{self.id}"


def development(dataset):
    if dataset == "spider":
        questions = json.loads((SPIDER / "dev.json").read_text())
        gold = (SPIDER / "dev_gold.sql").read_text().splitlines()
        for i, (q, g) in enumerate(zip(questions, gold, strict=True)):
            sql, db = g.strip().split("\t")
            if (sql, db) != (q["query"].strip(), q["db_id"]):
                raise ValueError(f"Spider alignment at {i}")
            yield Case(
                dataset,
                str(i),
                SPIDER / "database" / db / f"{db}.sqlite",
                q["question"],
                sql,
            )
    elif dataset == "bird":
        for line in (RAW / "bird.jsonl").read_text().splitlines():
            q = json.loads(line)
            db = q["db_id"]
            yield Case(
                dataset,
                str(q["question_id"]),
                BIRD / db / f"{db}.sqlite",
                q["question"],
                q["SQL"],
                evidence=q["evidence"],
                difficulty=q["difficulty"],
            )
    elif dataset == "ehrsql":

        def load(name):
            return json.loads((EHR / "valid" / f"{name}.json").read_text())

        questions = load("data")["data"]
        labels = load("label")
        answers = load("answer")
        if {
            q["id"] for q in questions
        } != labels.keys() or labels.keys() != answers.keys():
            raise ValueError("EHRSQL IDs")
        for q in questions:
            key = q["id"]
            sql = labels[key]
            yield Case(
                dataset,
                key,
                EHR / "mimic_iv.sqlite",
                q["question"],
                None if sql == "null" else sql,
                "2100-12-31 23:59:00",
                answer=answers[key],
            )
    else:
        raise ValueError(dataset)


def transfer(name):
    path = f"dataset/ehrsql/{name}/test.json"
    if digest(EHR22 / path) != EHR22_FILES[path]:
        raise ValueError(f"Changed source: {path}")
    for i, r in enumerate(json.loads((EHR22 / path).read_text()), 1):
        if r["is_impossible"] is not (r["query"] == "null") or r["db_id"] != name:
            raise ValueError(f"Bad label: {name} {i}")
        gold = None if r["is_impossible"] else r["query"]
        yield Case(name, str(i), EHR22 / f"{name}.sqlite", r["question"], gold, CLOCK)


def load(name, source=None, db=None):
    if name == "sihrd9":
        return [
            Case(
                name,
                c["id"],
                db,
                c["question"],
                c["gold_sql"],
                difficulty=c["difficulty"],
            )
            for c in sihrd9.cases(source)
        ]
    items = list(transfer(name) if name in DRIVE else development(name))
    if len(items) != sum(SIZES[name]):
        raise ValueError(f"Unexpected size: {name}")
    return items


def published(name):
    path = RAW / (name + ".zip")
    if digest(path) != FILES[path.name][1]:
        raise ValueError("Schema archive drift")
    with zipfile.ZipFile(path) as z:
        if name == "spider":
            return {
                r["db_id"]: labels(r)
                for r in json.loads(z.read("spider_data/tables.json"))
            }
        if name != "bird":
            raise ValueError("Unknown catalog")
        docs = {}
        for member in sorted(z.namelist()):
            parts = member.split("/")
            if (
                len(parts) != 6
                or parts[:3] != ["minidev", "MINIDEV", "dev_databases"]
                or parts[4] != "database_description"
                or not member.endswith(".csv")
            ):
                continue
            raw = z.read(member)
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", errors="replace")
            table = parts[-1][:-4].casefold()
            docs.setdefault(parts[3], {})[table] = {
                row["original_column_name"].strip().casefold(): (
                    row["column_description"] or row["column_name"] or ""
                ).strip()
                for row in csv.DictReader(StringIO(text))
                if row.get("original_column_name")
            }
        return docs


def labels(row):
    tables = row["table_names_original"]
    data = {t.casefold(): {} for t in tables}
    for (i, c), (j, label) in zip(
        row["column_names_original"], row["column_names"], strict=True
    ):
        if i != j:
            raise ValueError("Misaligned schema labels")
        if i >= 0:
            data[tables[i].casefold()][c.casefold()] = label
    return data


def bind(source, names):
    return dict(
        tables={
            t: dict(
                columns={
                    c: source.get(t.casefold(), {}).get(c.casefold(), "") for c in cols
                }
            )
            for t, cols in names.items()
        }
    )


def dictionaries(name, source=None):
    """Authorized definitions per database. The three EHR have none."""
    if name == "sihrd9":
        document = sihrd9.dictionary(source)
        return lambda database: document
    if name in ("spider", "bird"):
        docs = published(name)
        return lambda database: bind(docs[database.path.stem], database.names)
    return lambda database: {}


SEED = "gha-20261221-v1"

CLINICAL = ("answerable", "unanswerable")

QUOTAS = {
    "sihrd9": dict.fromkeys(("facil", "media", "dificil", "muito_dificil"), 25),
    "spider": dict.fromkeys(("easy", "medium", "hard", "extra"), 25),
    "bird": {"simple": 2, "moderate": 6, "challenging": 92},
    "ehrsql": dict(zip(CLINICAL, (80, 20), strict=True)),
    "eicu": dict(zip(CLINICAL, (67, 33), strict=True)),
    "mimic_iii": dict(zip(CLINICAL, (67, 33), strict=True)),
}

SIZES = {
    "sihrd9": (100, 100, 100, 100),
    "spider": (248, 446, 174, 166),
    "bird": (8, 32, 460),
    "ehrsql": (931, 232),
    "eicu": (1204, 588),
    "mimic_iii": (1198, 588),
}


def positions(dataset, labels):
    """Zero-based source offsets in evaluation order, including the SIHRD9 prefix."""
    quotas = QUOTAS[dataset]
    if Counter(labels) != dict(zip(quotas, SIZES[dataset], strict=True)):
        raise ValueError(f"Unexpected strata in {dataset}")
    pools = {k: [i for i, label in enumerate(labels) if label == k] for k in quotas}
    result = []
    if dataset == "sihrd9":
        result = [i for group in zip(*pools.values(), strict=True) for i in group][:50]
    initial = set(result)
    for k, group in pools.items():
        remaining = (i for i in group if i not in initial)
        pools[k] = sorted(
            remaining,
            key=lambda i: sha256(f"{SEED}/{dataset}/{k}/{i}".encode()).digest(),
        )
    counts = Counter(labels[i] for i in result)
    # Resume the four-level interleave at item 51 (hard), without reselecting.
    order = list(quotas)
    offset = len(result) % len(order)
    for k in order:
        pools[k] = pools[k][: quotas[k] - counts[k]]
    result.extend(
        pools[k][j]
        for j in range(max(quotas.values()))
        for k in order[offset:] + order[:offset]
        if j < len(pools[k])
    )
    if len(set(result)) != 100 or Counter(labels[i] for i in result) != quotas:
        raise ValueError("Incomplete sample")
    return result


def spider_levels():
    check_repos()
    suite = RAW / "suite"
    spec = importlib.util.spec_from_file_location(
        "spider_evaluation", suite / "evaluation.py"
    )
    module = importlib.util.module_from_spec(spec)
    # Hardness reads the published SQL trees. The tokenizer import is never used.
    tokenizer = ModuleType("nltk")
    tokenizer.word_tokenize = None
    absent = sys.modules.setdefault("nltk", tokenizer) is tokenizer
    sys.path.insert(0, str(suite))
    try:
        spec.loader.exec_module(module)
    finally:
        del sys.path[0]
        if absent:
            del sys.modules["nltk"]
    evaluator = module.Evaluator()
    return [
        evaluator.eval_hardness(r["sql"])
        for r in json.loads((SPIDER / "dev.json").read_text())
    ]


def sample(name, items):
    """Zero-based positions of the fixed 100-question development sample."""
    if name == "spider":
        labels = spider_levels()
    elif name in ("bird", "sihrd9"):
        labels = [c.difficulty for c in items]
    else:
        labels = [CLINICAL[c.gold is None] for c in items]
    return positions(name, labels)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    prepare()
