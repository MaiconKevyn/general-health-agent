import json
from dataclasses import dataclass
from pathlib import Path

from .prepare import RAW, SPIDER, BIRD, EHR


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


def cases(dataset):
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


SIZES = {"spider": 1034, "bird": 500, "ehrsql": 1163}


def load(dataset):
    items = list(cases(dataset))
    if len(items) != SIZES[dataset] or len({c.id for c in items}) != len(items):
        raise ValueError(f"Unexpected count or duplicate IDs in {dataset}")
    return items
