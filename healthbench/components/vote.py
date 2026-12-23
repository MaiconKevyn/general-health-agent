"""Choose among finished queries by agreement of their local results.

The rule uses only the rows that each query returns. It never sees a reference,
an evaluator, a dataset name or a score.
"""

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from math import isfinite

TIMEOUT_S = 10
ERROR = "error"
REFUSED = "refused"


def value(x):
    if x is None:
        return ("null",)
    if isinstance(x, (bool, int, float, Decimal)):
        n = float(x)
        # Compare numbers at nine significant digits, whatever their SQL type.
        return ("number", f"{n:.9g}" if isfinite(n) and n else str(abs(n)))
    if isinstance(x, (date, datetime)):
        return ("text", x.isoformat(sep=" ") if isinstance(x, datetime) else str(x))
    if isinstance(x, bytes):
        return ("bytes", x.hex())
    return ("text", str(x))


def signature(rows):
    """Rows as a multiset. Column order and repeated rows matter, row order does not."""
    return tuple(sorted(Counter(tuple(map(value, r)) for r in rows).items()))


@dataclass(frozen=True)
class Candidate:
    name: str
    sql: str | None
    result: object  # ERROR, REFUSED or a signature


def candidate(name, sql, execute, invalid=False):
    if invalid:
        return Candidate(name, sql, ERROR)
    if sql is None:
        return Candidate(name, None, REFUSED)
    try:
        return Candidate(name, sql, signature(execute(sql)))
    except Exception:
        return Candidate(name, sql, ERROR)


def choose(candidates):
    """Candidates arrive in priority order. Return the winner and its votes."""
    if not candidates:
        raise ValueError("Expected at least one candidate")
    votes = Counter(c.result for c in candidates if c.result != ERROR)
    if not votes:
        return candidates[0], 0
    top = max(votes.values())
    return next(c for c in candidates if votes.get(c.result) == top), top
