"""RQ1. Restore the stored spelling of a text literal, without another model call."""

import re
import sqlite3
import time
from contextlib import closing

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from ..adapters.sqlite import connect
from .values import quote

MAX_LOOKUPS = 16
MAX_SQL_BYTES = 100_000
MAX_LITERAL = 512
BUDGET_S = 2.0


def candidates(sql):
    """Accept only direct equality on a local physical source with a token span."""
    trees = sqlglot.parse(sql, read="sqlite")
    if len(trees) != 1 or not isinstance(trees[0], exp.Query):
        return
    for scope in traverse_scope(trees[0]):
        sources = {k.lower(): v for k, v in scope.selected_sources.items()}
        for eq in scope.find_all(exp.EQ):
            col, val = eq.this, eq.expression
            if not (
                isinstance(col, exp.Column)
                and isinstance(val, exp.Literal)
                and val.is_string
                and len(val.this) <= MAX_LITERAL
                and re.search("[a-zA-Z]", val.this)
            ):
                continue
            if col.table:
                source = sources.get(col.table.lower())
            else:
                source = next(iter(sources.values())) if len(sources) == 1 else None
            if not source:
                continue
            table = source[1]
            if (
                not isinstance(table, exp.Table)
                or not isinstance(table.this, exp.Identifier)
                or table.db.lower() not in ("", "main")
                or table.catalog
            ):
                continue
            start, end = val.meta.get("start"), val.meta.get("end")
            if (
                start is None
                or end is None
                or sql[start : end + 1] != literal(val.this)
            ):
                continue
            yield (start, end + 1), (table.name, col.name, val.this)


def literal(value):
    return "'" + value.replace("'", "''") + "'"


def lookup(db, table, field, value):
    if not db.execute(
        """SELECT 1 FROM pragma_table_list
        WHERE schema='main' AND type='table' AND name=? COLLATE NOCASE
        AND name NOT GLOB 'sqlite_*'""",
        (table,),
    ).fetchone():
        return "unresolved", None
    if not db.execute(
        "SELECT 1 FROM pragma_table_info(?) WHERE name=? COLLATE NOCASE", (table, field)
    ).fetchone():
        return "unresolved", None
    col = quote(field)
    hits = db.execute(
        f"SELECT DISTINCT {col} COLLATE BINARY FROM main.{quote(table)} "
        f"WHERE typeof({col})='text' AND {col} COLLATE NOCASE=? LIMIT 2",
        (value,),
    ).fetchall()
    if not hits:
        return "missing", None
    if len(hits) > 1:
        return "ambiguous", None
    stored = hits[0][0]
    if stored == value:
        return "exact", None
    # Refuse byte-lossy or non-case changes, including embedded NULs.
    if "\0" in stored or stored.lower() != value.lower():
        return "unresolved", None
    return "replaced", stored


def validate_sql(path, sql):
    """Return validated SQL plus an audit trace without copying literal values."""
    if not sql or not re.search(r"=\s*'", sql) or re.search(r"\bcollate\b", sql, re.I):
        return sql, {"status": "skipped", "checks": []}
    deadline = time.monotonic() + BUDGET_S
    if len(sql.encode()) > MAX_SQL_BYTES:
        return sql, {"status": "budget", "checks": []}
    checks = []
    edits = {}
    cache = {}
    try:
        with closing(connect(path)) as db:
            db.text_factory = str
            db.set_progress_handler(lambda: time.monotonic() > deadline, 2000)
            for span, key in candidates(sql):
                if key not in cache:
                    if len(cache) >= MAX_LOOKUPS or time.monotonic() > deadline:
                        return sql, {"status": "budget", "checks": []}
                    cache[key] = lookup(db, *key)
                reason, stored = cache[key]
                checks.append(
                    dict(
                        table=key[0],
                        column=key[1],
                        start=span[0],
                        end=span[1],
                        decision=reason,
                    )
                )
                if stored is not None:
                    edits[span] = literal(stored)
    except (
        sqlglot.errors.SqlglotError,
        RecursionError,
        ValueError,
        sqlite3.Error,
    ) as exc:
        return sql, {"status": "fallback", "reason": type(exc).__name__, "checks": []}
    for (a, b), replacement in sorted(edits.items(), reverse=True):
        sql = sql[:a] + replacement + sql[b:]
    return sql, {"status": "changed" if edits else "unchanged", "checks": checks}


def apply(db, prediction):
    before = prediction.get("sql")
    start = time.monotonic()
    sql, trace = validate_sql(db, before)
    trace["elapsed_s"] = round(time.monotonic() - start, 6)
    result = dict(prediction, raw_sql=before, grounding=trace)
    if "sql" in prediction:
        result["sql"] = sql
    return result
