"""Aggregate column shapes from the first rows. Never keeps a literal value."""

from collections import Counter
import re

from .values import quote

LEGEND = "First rows, complete flag, fields [distinct non-null, null fraction, top non-null fraction, optional common shape A letter 9 digit _ other + run]. Samples do not establish constraints."
SAMPLE = 20000
VOCABULARY = 50000
TYPES = r"(?:(?:U?BIG|U?SMALL|U?TINY|U?)?INT(?:EGER)?|VARCHAR|CHAR|TEXT|DOUBLE|FLOAT|REAL|BOOLEAN|NUMERIC|DECIMAL)(?:\([\d, ]+\))?"


def shape(value):
    # Never retain the literal, even its punctuation.
    classes = "".join(
        "A" if c.isalpha() else "9" if c.isdigit() else "_" for c in value
    )
    return re.sub(r"(.)\1{5,}", r"\1+", classes[:24])


def ratio(n, d):
    return round(n / d, 3) if d else None


def summarize(values, size):
    counts = Counter(values)
    info = [
        len(counts),
        ratio(size - len(values), size),
        ratio(max(counts.values(), default=0), len(values)),
    ]
    if values and isinstance(values[0], str):
        patterns = Counter(
            shape(v) for v in values if isinstance(v, str) and len(v) <= 96
        )
        if patterns:
            pattern, n = patterns.most_common(1)[0]
            if n >= 10 and n >= len(values) * 0.6:
                info.append(pattern)
    return info


def profile(db, tables, public=()):
    """Inspect authorized tables. Public lookup tables use a larger prefix."""
    stats = {}
    for table in sorted(tables):
        fields = db.execute(
            "SELECT name,type FROM pragma_table_info(?) ORDER BY cid", [table]
        ).fetchall()
        if not fields:
            raise ValueError("Missing table")
        eligible = [
            c
            for c, t in fields
            if not re.match(r"^(DATE|TIMESTAMP|DATETIME)\b", t, re.I)
            and re.fullmatch(TYPES, t, re.I)
        ]
        if not eligible:
            continue
        limit = VOCABULARY if table in public else SAMPLE
        rows = db.execute(
            f"SELECT {', '.join(map(quote, eligible))} "
            f"FROM main.{quote(table)} LIMIT {limit + 1}"
        ).fetchall()
        size = min(len(rows), limit)
        stats[table] = [
            size,
            len(rows) <= limit,
            {
                col: summarize([r[i] for r in rows[:limit] if r[i] is not None], size)
                for i, col in enumerate(eligible)
            },
        ]
    return {
        "legend": LEGEND,
        "tables": stats,
    }
