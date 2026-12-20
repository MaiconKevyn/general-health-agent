"""Database-derived evidence for E.1–E.5. No benchmark, model or evaluator imports."""

from collections import Counter, defaultdict
from difflib import SequenceMatcher
from itertools import combinations
import re

from .linker import words
from .profiler import PRIVATE, quote

VARIANTS = ("e1", "e2", "e3", "e4", "e5")
SAMPLE = 20000
VOCAB = 50000


def _shape(value):
    # Never retain the literal, even its punctuation.
    classes = "".join(
        "A" if c.isalpha() else "9" if c.isdigit() else "_" for c in value
    )
    return re.sub(r"(.)\1{5,}", r"\1+", classes[:24])


def _ratio(n, d):
    return round(n / d, 3) if d else None


def _profile(values, size):
    counts = Counter(values)
    info = [
        len(counts),
        _ratio(size - len(values), size),
        _ratio(max(counts.values(), default=0), len(values)),
    ]
    if values and isinstance(values[0], str):
        patterns = Counter(
            _shape(v) for v in values if isinstance(v, str) and len(v) <= 96
        )
        if patterns:
            pattern, n = patterns.most_common(1)[0]
            if n >= 10 and n >= len(values) * 0.6:
                info.append(pattern)
    return info


def _time(db, table, dates):
    # Only coarse endpoints and ordering, never individual timestamps.
    expr = []
    for col in dates:
        field = quote(col)
        expr.extend([f"min({field})", f"max({field})"])
    pairs = list(combinations(dates, 2))[:12]
    for a, b in pairs:
        left, right = quote(a), quote(b)
        expr.extend(
            f"count(*) FILTER (WHERE {left}{op}{right})" for op in ("<", "=", ">")
        )
    row = iter(
        db.execute(f"SELECT {', '.join(expr)} FROM main.{quote(table)}").fetchone()
    )

    def year(v):
        return int(s[:4]) if re.match(r"^\d{4}-\d\d-\d\d", s := str(v)) else None

    bounds = {k: [year(next(row)), year(next(row))] for k in dates}
    order = []
    for a, b in pairs:
        counts = [next(row) for _ in range(3)]
        if sum(counts) >= 10:
            order.append([a, b, *[_ratio(n, sum(counts)) for n in counts]])
    return {"years": bounds, "pair_fractions_lt_eq_gt": order}


def _links(columns, keys):
    # Only declared single keys or fully observed unique columns can be targets.
    edges = []
    for (table, col), (values, _) in columns.items():
        if not values:
            continue
        distinct = set(values)
        for (other, field), (target, full) in keys.items():
            if other == table or not target or type(values[0]) is not type(target[0]):
                continue
            same = col.casefold() == field.casefold()
            if not same and (not full or len(distinct) < 50):
                continue
            # Dense integer domains (small counters, ordinal bins) overlap by chance.
            if (
                not same
                and isinstance(target[0], int)
                and max(target) - min(target) + 1 < 2 * len(target)
            ):
                continue
            coverage = (
                _ratio(len(distinct.intersection(target)), len(distinct))
                if full
                else None
            )
            if coverage is not None and coverage < (0.5 if same else 0.97):
                continue
            edges.append(
                [
                    f"{table}.{col}",
                    f"{other}.{field}",
                    coverage,
                    len(values) > len(distinct),
                ]
            )
    return sorted(
        edges,
        key=lambda e: (
            e[0].split(".")[-1].lower() != e[1].split(".")[-1].lower(),
            e[0],
            e[1],
        ),
    )[:48]


class PublicIndex:
    """Search only explicitly approved vocabulary. Preserve ties as candidates."""

    def __init__(self):
        self.entries = defaultdict(set)
        self.prefix = defaultdict(set)

    def add(self, field, value):
        if (
            not isinstance(value, str)
            or not 1 <= len(value) <= 96
            or "@" in value
            or not value.isprintable()
        ):
            return
        key = "".join(words(value))
        if len(key) < 3 or key.isdigit() and len(key) < 5:
            return
        self.entries[key].add((field, value))
        if len(key) >= 6 and key.isalpha():
            self.prefix[key[:3], len(key)].add(key)

    def search(self, question):
        terms = words(question)
        hits = {}
        for i, token in enumerate(terms):
            for count in range(1, min(6, len(terms) - i) + 1):
                key = "".join(terms[i : i + count])
                if key in self.entries:
                    hits[key] = 1.0
            if token.isalpha() and len(token) >= 6 and token not in self.entries:
                for n in (len(token) - 1, len(token), len(token) + 1):
                    for candidate in self.prefix.get((token[:3], n), ()):
                        score = SequenceMatcher(None, token, candidate).ratio()
                        if score >= 0.88:
                            hits[candidate] = max(score, hits.get(candidate, 0))
        matches = []
        for key in sorted(hits, key=lambda k: (-hits[k], -len(k), k)):
            group = self.entries[key]
            if len(group) + len(matches) <= 12:
                matches.extend(
                    [field, value, round(hits[key], 3)]
                    for field, value in sorted(group)
                )
        return matches


class Discovery:
    def __init__(self, stats, relations, temporal, index):
        self.stats = stats
        self.relations = relations
        self.temporal = temporal
        self.index = index

    @classmethod
    def inspect(cls, db, tables, public=()):
        """Inspect authorized physical tables via a read-only SQLite or DuckDB connection."""
        tables, public = set(tables), set(public)
        if not public <= tables:
            raise ValueError("Public vocabulary outside authorized scope")
        stats, primary, columns, targets, temporal = {}, {}, {}, {}, {}
        index = PublicIndex()
        for table in sorted(tables):
            fields = db.execute(
                "SELECT name,type,pk FROM pragma_table_info(?) ORDER BY cid", [table]
            ).fetchall()
            if not fields:
                raise ValueError("Missing table")
            pk = [c for c, _, p in fields if p]
            if pk:
                primary[table] = pk
            dates = [
                c
                for c, t, _ in fields
                if re.match(r"^(DATE|TIMESTAMP|DATETIME)\b", t, re.I)
            ]
            if dates:
                temporal[table] = _time(db, table, dates)
            eligible = [
                (c, t)
                for c, t, _ in fields
                if c not in dates
                and re.fullmatch(
                    r"(?:(?:U?BIG|U?SMALL|U?TINY|U?)?INT(?:EGER)?|VARCHAR|CHAR|TEXT|DOUBLE|FLOAT|REAL|BOOLEAN|NUMERIC|DECIMAL)(?:\([\d, ]+\))?",
                    t,
                    re.I,
                )
            ]
            if not eligible:
                continue
            fields_sql = ", ".join(quote(c) for c, _ in eligible)
            limit = VOCAB if table in public else SAMPLE
            rows = db.execute(
                f"SELECT {fields_sql} FROM main.{quote(table)} LIMIT {limit + 1}"
            ).fetchall()
            full = len(rows) <= limit
            size = min(len(rows), limit)
            features = {}
            for pos, (col, dtype) in enumerate(eligible):
                values = [r[pos] for r in rows[:limit] if r[pos] is not None]
                features[col] = _profile(values, size)
                if (
                    table in public
                    and not PRIVATE.search(col)
                    and re.search("CHAR|TEXT", dtype, re.I)
                ):
                    for v in sorted(set(values), key=str):
                        index.add(f"{table}.{col}", v)
                if not re.search(
                    "FLOAT|DOUBLE|REAL|BOOLEAN|NUMERIC|DECIMAL", dtype, re.I
                ):
                    columns[table, col] = (values, full)
                    if pk == [col] or (
                        full and size >= 20 and len(set(values)) == size
                    ):
                        targets[table, col] = columns[table, col]
            stats[table] = [size, full, features]
        return cls(
            stats,
            {
                "declared_primary_keys": primary,
                "possible_links_source_to_key_distinct_coverage_or_unknown_repeats_in_sample": _links(
                    columns, targets
                ),
                "caution": "Sample overlap or shared names do not establish meaning. Only a key proves uniqueness. Verify join grain to avoid multiplying entities.",
            },
            temporal,
            index,
        )

    def evidence(self, variant, question, base=None):
        if variant not in VARIANTS:
            raise ValueError("Unknown discovery variant")
        result = dict(base or {})
        if variant in ("e1", "e5"):
            result["profile"] = {
                "legend": "First rows, complete flag, fields [distinct non-null, null fraction, top non-null fraction, optional common shape A letter 9 digit _ other + run]. Samples do not establish constraints.",
                "tables": self.stats,
            }
        if variant in ("e2", "e5"):
            result["relationships"] = self.relations
        if variant in ("e3", "e5"):
            result["lookup_candidates_field_value_similarity"] = self.index.search(
                question
            )
        if variant in ("e4", "e5"):
            result["temporal"] = {
                "tables": self.temporal,
                "caution": "Observed year bounds and pairwise chronology are not reporting policies. Use the event requested in the question.",
            }
        return result
