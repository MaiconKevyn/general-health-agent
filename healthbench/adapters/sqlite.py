"""Read-only SQLite files."""

from contextlib import closing
from functools import cached_property
from pathlib import Path
import re
import sqlite3
import time

from ..components import compiler
from . import QueryError, columns, digest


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


def check_sqlite(path, sql):
    if len(sql.encode()) > 100_000 or not re.match(r"\s*(SELECT|WITH)\b", sql, re.I):
        return compiler.Check("blocked")
    with closing(connect(path)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8_000_000)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 100_000)
        db.set_authorizer(authorize)
        deadline = time.monotonic() + 5
        db.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        try:
            db.execute("EXPLAIN QUERY PLAN " + sql).fetchone()
        except sqlite3.OperationalError as exc:
            if (
                getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_ERROR
                and "not authorized" not in str(exc).lower()
            ):
                return compiler.error(exc)
            return compiler.Check("blocked")
        except (sqlite3.Error, ValueError):
            return compiler.Check("blocked")
    return compiler.Check("ok")


class SQLite:
    dialect = "SQLite"
    public = frozenset()

    def __init__(self, path):
        self.path = Path(path)
        # Literal spelling is checked against the database itself.
        self.lookup = self.path

    def fingerprint(self):
        self.stamp()
        return digest(self.path)

    def stamp(self):
        """A cheap check for changes between questions."""
        wal = Path(f"{self.path}-wal")
        if wal.exists() and wal.stat().st_size:
            raise ValueError("Use a static SQLite snapshot")
        info = self.path.stat()
        return info.st_size, info.st_mtime_ns

    def connect(self):
        return closing(connect(self.path))

    @cached_property
    def ddl(self):
        return schema(self.path)

    @cached_property
    def names(self):
        with self.connect() as db:
            return columns(db)

    def compile(self, sql):
        return check_sqlite(self.path, sql)

    def execute(self, sql, timeout=30):
        if not re.match(r"\s*(SELECT|WITH)\b", sql, re.I):
            raise ValueError("Expected a SELECT")
        try:
            return execute(self.path, sql, timeout)
        except sqlite3.OperationalError as exc:
            # Authorization, resource, time and I/O failures are not SQL mistakes.
            if (
                getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_ERROR
                and "not authorized" not in str(exc).lower()
            ):
                raise QueryError(str(exc)) from exc
            raise
