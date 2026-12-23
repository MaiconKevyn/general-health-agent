"""Read-only DuckDB files with an explicit list of authorized tables."""

from contextlib import closing, nullcontext
from functools import cached_property
import json
import os
from pathlib import Path
import sqlite3
import threading
import time

from ..components import compiler
from ..components.values import quote
from . import QueryError, columns, digest


def connect(path, spill=None, *, threads=4, memory="4GB"):
    import duckdb

    config = {
        "enable_external_access": False,
        "threads": threads,
        "memory_limit": memory,
        "allow_unsigned_extensions": False,
        "autoinstall_known_extensions": False,
        "autoload_known_extensions": False,
    }
    if spill is not None:
        config |= {"temp_directory": str(spill), "max_temp_directory_size": "8GB"}
    return duckdb.connect(str(path), read_only=True, config=config)


def validate(db, sql, allowed):
    import duckdb

    if len(sql.encode()) > 100000:
        raise ValueError("SQL length")
    statements = db.extract_statements(sql)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise ValueError("Expected one SELECT")
    ast = json.loads(db.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0])
    if ast["error"]:
        raise ValueError("Unrecognized statement")
    stack = [ast]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        if not isinstance(node, dict):
            continue
        if node.get("type") == "TABLE_FUNCTION":
            function = node.get("function", {})
            if (
                function.get("class") != "FUNCTION"
                or function.get("catalog")
                or function.get("schema")
                or function.get("function_name", "").lower()
                not in {"range", "generate_series"}
            ):
                raise ValueError("Table function")
        if node.get("type") == "BASE_TABLE" and (
            node.get("catalog_name")
            or node.get("schema_name", "").lower() not in ("", "main")
        ):
            raise ValueError("Schema")
        stack.extend(node.values())
    if not {name.lower() for name in db.get_table_names(sql)} <= allowed:
        raise ValueError("Unauthorized relation")


def execute(db, sql, allowed, timeout=30):
    deadline = time.monotonic() + timeout
    timer = threading.Timer(timeout, db.interrupt)
    timer.start()
    try:
        validate(db, sql, allowed)
        cursor = db.execute(sql)
        rows = []
        size = 0
        while batch := cursor.fetchmany(512):
            size += sum(len(str(r).encode()) for r in batch)
            if size > 32_000_000 or len(rows) + len(batch) > 100000:
                raise OverflowError("Result limit")
            rows.extend(batch)
        if time.monotonic() > deadline:
            raise TimeoutError
        return rows
    finally:
        timer.cancel()
        timer.join()


def check(db, sql, allowed):
    import duckdb

    deadline = time.monotonic() + 5
    timer = threading.Timer(5, db.interrupt)
    timer.start()
    try:
        validate(db, sql, allowed)
        db.execute("EXPLAIN " + sql).fetchone()
    except (
        duckdb.BinderException,
        duckdb.ParserException,
        duckdb.CatalogException,
    ) as exc:
        return compiler.error(exc)
    except (duckdb.Error, ValueError):
        return compiler.Check("blocked")
    finally:
        timer.cancel()
        timer.join()
    return compiler.Check("ok" if time.monotonic() <= deadline else "blocked")


class DuckDB:
    """Values leave the database only from `public` lookup tables."""

    dialect = "DuckDB"

    def __init__(self, path, tables, public, folder, **limits):
        self.path = Path(path)
        self.tables, self.public = frozenset(tables), frozenset(public)
        if not self.public <= self.tables:
            raise ValueError("Public vocabulary outside the authorized tables")
        self.folder = Path(folder)
        self.db = connect(self.path, self.folder / "spill", **limits)

    def close(self):
        self.db.close()

    def fingerprint(self):
        return digest(self.path)

    def stamp(self):
        info = self.path.stat()
        return info.st_size, info.st_mtime_ns

    def connect(self):
        return nullcontext(self.db)

    @cached_property
    def names(self):
        return columns(self.db, self.tables)

    @cached_property
    def _mirror(self):
        """DDL of every table and a SQLite copy of the public lookups only."""
        self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        path = self.folder / "lookup.sqlite"
        tmp = path.with_suffix(".tmp")
        tmp.unlink(missing_ok=True)
        ddl = []
        with closing(sqlite3.connect(tmp)) as copy, copy:
            for table in sorted(self.tables):
                fields = self.db.execute(
                    """SELECT column_name, data_type FROM information_schema.columns
                    WHERE table_schema='main' AND table_name=? ORDER BY ordinal_position""",
                    [table],
                ).fetchall()
                if not fields:
                    raise ValueError("Missing authorized table")
                body = ", ".join(f"{quote(k)} {t}" for k, t in fields)
                statement = f"CREATE TABLE {quote(table)} ({body})"
                ddl.append(statement + ";")
                if table in self.public:
                    copy.execute(statement)
                    rows = self.db.execute(
                        f"SELECT * FROM main.{quote(table)}"
                    ).fetchall()
                    marks = ", ".join("?" for _ in fields)
                    copy.executemany(
                        f"INSERT INTO {quote(table)} VALUES ({marks})", rows
                    )
        os.replace(tmp, path)
        return "\n".join(ddl), path

    @property
    def ddl(self):
        return self._mirror[0]

    @property
    def lookup(self):
        return self._mirror[1]

    def compile(self, sql):
        return check(self.db, sql, self.tables)

    def execute(self, sql, timeout=30):
        import duckdb

        try:
            return execute(self.db, sql, self.tables, timeout)
        except (
            duckdb.BinderException,
            duckdb.CatalogException,
            duckdb.ParserException,
            duckdb.ConversionException,
        ) as exc:
            raise QueryError(str(exc)) from exc
