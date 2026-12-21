"""Locate possible owners of a column mentioned in a compiler diagnostic."""

from contextlib import closing
import re

from .. import database

COLUMN = re.compile(
    r'(?:no such column: |ambiguous column name: |does not have a column named |Referenced column |Ambiguous reference to column name )["`]?([\w.]+)',
    re.I,
)


def owners(path, diagnostic):
    """Only schema metadata, scoped to the authorized database or catalog mirror."""
    found = COLUMN.search(diagnostic)
    if not found:
        return []
    name = found[1].split(".")[-1]
    with closing(database.connect(path)) as db:
        matches = db.execute(
            """
            SELECT t.name, c.name FROM sqlite_schema AS t JOIN pragma_table_info(t.name) AS c
            WHERE t.type='table' AND t.name NOT GLOB 'sqlite_*'
              AND c.name=? COLLATE NOCASE ORDER BY t.name LIMIT 12
        """,
            (name,),
        ).fetchall()
    return [f"{t}.{c}" for t, c in matches]
