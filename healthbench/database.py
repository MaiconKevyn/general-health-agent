"""The agent can inspect DDL. Only the local evaluator executes model output."""

import sqlite3
import time
from contextlib import closing


def connect(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    db.text_factory = lambda b: b.decode(errors="ignore")
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    return db


def schema(path):
    with closing(connect(path)) as db:
        ddl = db.execute("""SELECT sql FROM sqlite_schema
           WHERE type IN ('table', 'view', 'index') AND name NOT GLOB 'sqlite_*'
           AND sql IS NOT NULL ORDER BY type DESC,name""")
        return ";\n".join(sql for (sql,) in ddl) + ";"


def authorize(action, arg1, arg2, database, trigger):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if (
        action == sqlite3.SQLITE_READ
        and database in ("main", None)
        and not arg1.lower().startswith("sqlite_")
    ):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and arg2.lower() not in {
        "load_extension",
        "readfile",
        "writefile",
        "eval",
    }:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def execute(path, sql, timeout=30):
    with closing(connect(path)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8_000_000)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 100_000)
        db.set_authorizer(authorize)
        deadline = time.monotonic() + timeout
        db.set_progress_handler(lambda: time.monotonic() > deadline, 5000)
        cur = db.execute(sql)
        if cur.description is None:
            raise ValueError("Missing SELECT")
        rows = []
        size = 0
        for row in cur:
            size += sum(len(x) if isinstance(x, (str, bytes)) else 8 for x in row)
            if len(rows) >= 100_000 or size > 32_000_000:
                raise ValueError("Result limit exceeded")
            rows.append(row)
        return rows
