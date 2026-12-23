"""Local agreement on a fixed draft. Never use references to select a query."""

from dataclasses import dataclass
from math import sqrt

import sqlglot
from sqlglot import errors


@dataclass
class Trial:
    sql: str | None
    rows: list
    signal: str


def structure(sql):
    try:
        return sqlglot.parse_one(sql, read="sqlite").sql(
            dialect="sqlite", normalize=True, comments=False
        )
    except (errors.SqlglotError, RecursionError, ValueError):
        return None


def agreement(draft, checks):
    """Count only matching structures among exact, ordered result matches."""
    canonical = structure(draft.sql)
    same_rows = same_sql = 0
    if draft.signal == "ok":
        for other in checks:
            if other.signal == "ok" and draft.rows == other.rows:
                same_rows += 1
                same_sql += int(
                    canonical is not None and structure(other.sql) == canonical
                )
    return same_rows, same_sql


@dataclass(frozen=True)
class Calibration:
    """Counts from an independent calibration split, never the evaluation inputs."""

    # ((matching results, matching structures), correct SQL, total SQL)
    bins: tuple
    threshold: float

    def __post_init__(self):
        if not 0 < self.threshold <= 1:
            raise ValueError("Expected precision threshold in (0, 1]")
        seen = set()
        for key, hits, n in self.bins:
            if (
                not isinstance(key, tuple)
                or len(key) != 2
                or key in seen
                or not 0 <= key[1] <= key[0] <= 2
                or not 0 <= hits <= n
                or n <= 0
                or not all(type(x) is int for x in (*key, hits, n))
            ):
                raise ValueError("Invalid calibration bin")
            seen.add(key)

    def decide(self, key):
        for group, hits, n in self.bins:
            if group == key:
                p = hits / n
                z = 1.96
                lower = (
                    p + z * z / (2 * n) - z * sqrt((p * (1 - p) + z * z / (4 * n)) / n)
                ) / (1 + z * z / n)
                return dict(
                    precision=p, n=n, lower=lower, accept=lower >= self.threshold
                )
        return dict(precision=None, n=0, lower=None, accept=False)
