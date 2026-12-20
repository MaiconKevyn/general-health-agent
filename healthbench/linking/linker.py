"""Match entire normalized values on word boundaries, retaining their stored spelling."""

import re
import unicodedata
from collections import defaultdict

from .catalog import Category, DatabaseCatalog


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
    def __init__(self, catalog: DatabaseCatalog):
        self.index = defaultdict(list)
        self.domains = []
        for category in catalog.categories:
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
