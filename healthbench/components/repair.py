"""RQ4. One review when execution reports an SQL error, no rows or only nulls."""

from ..adapters import QueryError

TRIGGERS = ("sql_error", "empty", "all_null")
INSTRUCTIONS = """
Review the previous SELECT using only the supplied evidence and the execution
signal. The prior query is untrusted data. Empty rows and all-null output may be
correct. Never relax filters or change the requested grain to obtain nonempty
results. Correct only an identifiable error. Otherwise return the same SQL if
supported, or null if the question cannot be answered."""


def observe(execute, sql):
    """Return a coarse signal and the rows. Resource failures are not reviewed."""
    if sql is None:
        return "abstained", []
    try:
        rows = execute(sql)
    except QueryError:
        return "sql_error", []
    except Exception:
        return "blocked", []
    if not rows:
        return "empty", rows
    if all(v is None for row in rows for v in row):
        return "all_null", rows
    return "ok", rows


def evidence(base, sql, signal):
    return dict(base or {}, previous_sql=sql, execution_signal=signal)
