"""Retrieve schema definitions from a caller-approved, read-only data dictionary."""

from collections import Counter
from math import log
import re

from .linker import words, STOP

# Only declarative catalog text. This filter cannot make arbitrary files trusted.
EXCLUDE = re.compile(
    r"\b(?:invente|recalcule|select|insert|delete|update|drop|where|join|sql|ignore|regra\w*|rule\w*|junte|veja|use|filtre|never|nunca|resposta|gabarito|exemplo|prompt|benchmark|example|deve|consulte|evite|prefira|utilize|retorne)\b|[;?@]|://",
    re.I,
)
STAT = re.compile(
    r"(?:\b(?:soma da base|média|mean|sum of|bilhões|milhões)\b|^\s*\d+\s+[^=]+|\d[.,]\d{3}\b|\d+[.,]\d+%|\d+%|\b\d{5,}\b|\b\d+\s+(?:linhas|registros|rows|distinct|distintos|nulos|valores|casos)\b)",
    re.I,
)
COMMON = STOP | set(
    "para como qual quais quantos quantas entre mais por uma com dos das nos nas sem sobre todos todas cada onde indique incluir inclua mostre traga pelo pela considere total".split()
)


def clean(text):
    if not isinstance(text, str):
        return ""
    text = re.sub(r"\(ex\.[^)]*\)", "", text, flags=re.I)
    # Suppress measured totals or percentages in parentheses before splitting.
    text = re.sub(r"\([^()]*\)", lambda m: "" if STAT.search(m[0]) else m[0], text)
    clauses = re.split(r"(?<=\.)\s+|[;\n]|\s+—\s+", text)
    return " ".join(
        c.strip()
        for c in clauses
        if c.strip() and not EXCLUDE.search(c) and not STAT.search(c)
    )[:520]


def terms(text):
    return [
        w[:5] for w in words(text) if len(w) > 2 and w not in COMMON and not w.isdigit()
    ]


class Dictionary:
    def __init__(self, db, tables, doc):
        self.entries = {}
        self.dates = []
        for table in sorted(set(tables)):
            cols = db.execute(
                "SELECT name,type FROM pragma_table_info(?) ORDER BY cid", [table]
            ).fetchall()
            if not cols:
                raise ValueError("Unknown table")
            entry = doc.get("tables", {}).get(table, {})
            self._add(table, entry.get("description"))
            for name, kind in cols:
                key = f"{table}.{name}"
                meta = entry.get("columns", {}).get(name, {})
                self._add(
                    key,
                    meta.get("desc", meta.get("description"))
                    if isinstance(meta, dict)
                    else meta,
                )
                if re.match("DATE|TIMESTAMP", kind, re.I) and key in self.entries:
                    self.dates.append(key)
        if not self.entries:
            raise ValueError("No usable definitions for the authorized schema")
        self.index = {
            k: Counter(terms(k.split(".")[-1] + " " + v))
            for k, v in self.entries.items()
        }
        freq = Counter(t for row in self.index.values() for t in row)
        self.idf = {t: log((len(self.index) + 1) / (n + 0.5)) for t, n in freq.items()}
        self.mean = (
            sum(sum(c.values()) for c in self.index.values()) / len(self.index) or 1
        )

    def _add(self, key, text):
        value = clean(text)
        if value:
            self.entries[key] = value

    def lookup(self, question):
        query = set(terms(question))
        dated = bool(
            re.search(
                r"\b(?:19|20)\d\d\b|\b(?:anos?|meses|anual\w*|mensal\w*|diari\w*|period\w*|datas?|year\w*|months?|daily|time|dates?)\b",
                " ".join(words(question)),
            )
        )

        def score(k):
            freq = self.index[k]
            denom = 1.2 * (0.25 + 0.75 * sum(freq.values()) / self.mean)
            value = sum(
                self.idf[t] * freq[t] * 2.2 / (freq[t] + denom)
                for t in sorted(query.intersection(freq))
            )
            return value + int(dated and k in self.dates) * 4

        matches = sorted(
            ((score(k), k) for k in self.entries), key=lambda pair: (-pair[0], pair[1])
        )
        return {key: self.entries[key] for v, key in matches[:12] if v > 0}
