"""Bounded cross-column statistics from authorized physical relations."""

from collections import defaultdict
from itertools import combinations
from math import isfinite
from decimal import Decimal
import re

from .profiler import PRIVATE, quote
from .discovery import SAMPLE

MIN_GROUP = 20


def parts(field):
    return set(
        re.findall(r"[a-z]{3,}", re.sub(r"([a-z])([A-Z])", r"\1_\2", field).lower())
    )


def number(x):
    return isinstance(x, (int, float, Decimal)) and isfinite(x)


def profile(a, b):
    """Effect size and conditional quantiles. Never emit grouping literals."""
    groups = defaultdict(list)
    for v, w in zip(a, b, strict=True):
        if number(v) and number(w):
            groups[v].append(float(w))
    bins = [sorted(g) for _, g in sorted(groups.items()) if len(g) >= MIN_GROUP]
    if len(bins) < 2:
        return None
    n = sum(map(len, bins))
    mean = sum(map(sum, bins)) / n
    spread = sum((v - mean) ** 2 for g in bins for v in g)
    if not spread or not isfinite(spread):
        return None
    eta = sum(len(g) * (sum(g) / len(g) - mean) ** 2 for g in bins) / spread

    def summary(g):
        return [
            round(len(g) / n, 3),
            *[float(f"{g[(len(g) - 1) * p // 100]:.2g}") for p in (5, 50, 95)],
        ]

    return round(eta, 3), [summary(g) for g in bins]


def contrasts(db, tables):
    conditionals = []
    alternatives = []
    for table in sorted(set(tables)):
        fields = db.execute(
            "SELECT name,type,pk FROM pragma_table_info(?) ORDER BY cid", [table]
        ).fetchall()
        if not fields:
            raise ValueError("Missing table")
        dates = [
            k
            for k, t, _ in fields
            if re.match(r"^(DATE|DATETIME|TIMESTAMP)\b", t, re.I)
        ]
        nums = [
            k
            for k, t, p in fields
            if not p
            and not PRIVATE.search(k)
            and re.fullmatch(
                r"(?:U?(?:BIG|SMALL|TINY)?INT(?:EGER)?|BOOL(?:EAN)?|DOUBLE|REAL|FLOAT|NUMERIC|DECIMAL)(?:\([0-9, ]+\))?",
                t,
                re.I,
            )
        ]
        names = dates[:8] + nums[:48]
        if len(names) < 2:
            continue
        sql = ", ".join(map(quote, names))
        rows = db.execute(
            f"SELECT {sql} FROM main.{quote(table)} LIMIT {SAMPLE}"
        ).fetchall()
        if len(rows) < 2 * MIN_GROUP:
            continue
        values = dict(zip(names, zip(*rows, strict=True), strict=True))
        # Compare only complete ISO date prefixes; never export raw dates.
        for left, right in combinations(dates[:8], 2):
            seen = [
                (str(a)[:10], str(b)[:10])
                for a, b in zip(values[left], values[right], strict=True)
                if all(re.match(r"^\d{4}-\d\d-\d\d", str(v)) for v in (a, b))
            ]
            if len(seen) >= 2 * MIN_GROUP:
                ratios = [
                    round(sum(u[:j] != v[:j] for u, v in seen) / len(seen), 4)
                    for j in (4, 7, 10)
                ]
                alternatives.append([table, left, right, "calendar", *ratios])
        distinct = {k: len({v for v in values[k] if number(v)}) for k in nums[:48]}
        candidates = [k for k, n in distinct.items() if 1 < n <= len(rows) // 2]
        for left, right in combinations(candidates, 2):
            shared = parts(left) & parts(right)
            if shared:
                pairs = [
                    (u > 0, v > 0)
                    for u, v in zip(values[left], values[right], strict=True)
                    if number(u) and number(v)
                ]
                if len(pairs) >= 2 * MIN_GROUP:
                    ratios = [
                        round(sum((u, v) == xy for u, v in pairs) / len(pairs), 4)
                        for xy in ((True, False), (False, True), (True, True))
                    ]
                    alternatives.append([table, left, right, "positive", *ratios])
            for key, measure in ((left, right), (right, left)):
                if distinct[key] > 8 or distinct[measure] < 3:
                    continue
                result = profile(values[key], values[measure])
                if result and (shared or result[0] >= 0.1):
                    conditionals.append(
                        (bool(shared), result[0], [table, key, measure, *result])
                    )
    return {
        "f1": {
            "conditional_profiles": [
                v for _, _, v in sorted(conditionals, reverse=True)[:10]
            ],
            "legend": "First up to 20000 rows per table. [table, grouping field, numeric measure, variance fraction explained, groups ordered by grouping value]. Each group [share among retained groups, approximate p05, median, p95]. Groups below 20 omitted, labels hidden. Do not infer codes from position. Check for pre-transformed measures. Associations do not establish units.",
        },
        "f2": {
            "contrasts": alternatives[:24],
            "legend": "First up to 20000 rows per table, paired non-null values. [table, A, B, type, three fractions]. Calendar: different years, year-months, days. Positive: A alone positive, B alone positive, both positive. These are alternative interpretations to check, not policies or evidence of equivalence.",
        },
    }
