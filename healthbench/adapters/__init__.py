"""Access to one authorized database: permissions, dialect, limits and snapshot."""

import hashlib


class QueryError(Exception):
    """The database rejected the SQL text itself. The agent may try to correct it."""


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def columns(conn, tables=None):
    if tables is None:
        tables = [
            r[0]
            for r in conn.execute(
                "SELECT name FROM pragma_table_list WHERE schema='main' "
                "AND type='table' AND name NOT GLOB 'sqlite_*'"
            )
        ]
    return {
        t: [
            r[0]
            for r in conn.execute(
                "SELECT name FROM pragma_table_info(?) ORDER BY cid", [t]
            ).fetchall()
        ]
        for t in sorted(tables)
    }
