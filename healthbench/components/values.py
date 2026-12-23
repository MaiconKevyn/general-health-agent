"""RQ1. Offer stored category values that the question mentions."""

from collections import defaultdict
import re
import unicodedata

from pydantic import BaseModel, ConfigDict


class Category(BaseModel):
    model_config = ConfigDict(frozen=True)
    table: str
    column: str
    values: tuple[str, ...]


# Heuristic for public benchmarks only. Not a de-identification step.
PRIVATE = re.compile(
    r"address|e_?mail|phone|contact|password|token|secret|identifier|"
    r"comment|note|description|message|birth|username|patient|person|"
    r"subject|name|surname|postal|zip|url|text|content|summary|report|"
    r"narrative|history|detail|date|time|photo|image|path|uuid|guid|"
    r"(^|_)(id|key|ssn|mrn|dob|ip|hash|info|body|link|pid)($|_)",
    re.I,
)


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


MAX_VALUES = 4096
MAX_LENGTH = 96


def vocabulary(db):
    """Short categorical domains of a read-only SQLite connection."""
    categories = []
    tables = db.execute(
        "SELECT name FROM pragma_table_list WHERE schema='main' "
        "AND type='table' AND name NOT GLOB 'sqlite_*' ORDER BY name"
    )
    for (table,) in tables:
        columns = db.execute(
            "SELECT name, type FROM pragma_table_info(?) WHERE pk=0 ORDER BY cid",
            (table,),
        )
        for column, dtype in columns:
            if not re.search("CHAR|TEXT|CLOB", dtype, re.I) or PRIVATE.search(
                re.sub(r"([a-z])([A-Z])", r"\1_\2", column)
            ):
                continue
            field = quote(column)
            values = db.execute(
                f"SELECT DISTINCT {field} COLLATE BINARY FROM {quote(table)} "
                f"WHERE {field} IS NOT NULL LIMIT ?",
                (MAX_VALUES + 1,),
            )
            vocab = []
            for (v,) in values:
                if (
                    not isinstance(v, str)
                    or len(v) > MAX_LENGTH
                    or not v.isprintable()
                    or "@" in v
                ):
                    break
                vocab.append(v)
            else:
                if len(vocab) > MAX_VALUES:
                    continue
                vocab = [v for v in vocab if v.strip()]
                if vocab:
                    categories.append(
                        Category(table=table, column=column, values=sorted(vocab))
                    )
    return categories


def words(text: str) -> tuple[str, ...]:
    plain = "".join(
        c
        for c in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(c)
    )
    return tuple(re.findall(r"[^\W_]+", plain))


STOP = set(
    "and the for from with how what are was all any who where has have not this that other number total first last one two three more than time date year month day count each yes unknown none null".split()
)


class ValueLinker:
    def __init__(self, categories):
        self.index = defaultdict(list)
        self.domains = []
        for category in categories:
            for v in category.values:
                key = words(v)
                if not key or len(key) > 12 or not any(c.isalpha() for c in v):
                    continue
                if len(key) == 1 and (len(key[0]) < 3 or key[0] in STOP):
                    continue
                self.index[key].append((category.table, category.column, v))
            if len(category.values) <= 10 and sum(map(len, category.values)) <= 160:
                name = re.sub(r"([a-z])([A-Z])", r"\1 \2", category.column)
                terms = set(words(name)) - {
                    "type",
                    "category",
                    "status",
                    "name",
                    "unit",
                    "value",
                    "label",
                    "class",
                    "code",
                    "id",
                }
                terms = {w for w in terms if len(w) >= 3 and w not in STOP}
                if terms:
                    self.domains.append((terms, category))

    def resolve(self, question: str) -> list[Category]:
        tokens = words(question)
        matches = defaultdict(list)
        # Longest mentions first. Keep collisions rather than choosing a spelling.
        for size in range(min(len(tokens), 12), 0, -1):
            for i in range(len(tokens) - size + 1):
                for table, column, value in self.index.get(tokens[i : i + size], ()):
                    vals = matches[table, column]
                    if value not in vals:
                        vals.append(value)
        terms = set(tokens) | {s[:-1] for s in tokens if s.endswith("s")}
        for names, cat in self.domains:
            if names & terms:
                matches.setdefault((cat.table, cat.column), cat.values)
        return [
            Category(table=t, column=c, values=vs)
            for (t, c), vs in matches.items()
            if len(vs) <= 10
        ][:8]

    def evidence(self, question):
        matches = self.resolve(question)
        if matches:
            return {
                "candidate_database_values": [
                    m.model_dump(mode="json") for m in matches
                ]
            }
