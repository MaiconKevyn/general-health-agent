"""Discover short, bounded categorical vocabularies in public SQLite databases."""

import re
from contextlib import closing
from pathlib import Path

from ..database import connect
from .catalog import Category, DatabaseCatalog

# Heuristic for public benchmarks only. Not a de-identification step.
PRIVATE = re.compile(
    r"address|e_?mail|phone|contact|password|token|secret|identifier|"
    r"comment|note|description|message|birth|username|patient|person|"
    r"subject|name|surname|postal|zip|url|text|content|summary|report|"
    r"narrative|history|detail|date|time|photo|image|path|uuid|guid|"
    r"(^|_)(id|key|ssn|mrn|dob|ip|hash|info|body|link|pid)($|_)",
    re.I,
)


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


class DataProfiler:
    max_values = 4096
    max_length = 96

    def profile(self, path: Path) -> DatabaseCatalog:
        categories = []
        with closing(connect(path)) as db:
            tables = db.execute(
                "SELECT name FROM pragma_table_list WHERE schema='main' "
                "AND type='table' AND name NOT GLOB 'sqlite_*' ORDER BY name"
            )
            for (table,) in tables:
                columns = db.execute(
                    "SELECT name, type FROM pragma_table_info(?) WHERE pk=0 ORDER BY cid",
                    (table,),
                )
                for column, dtype in columns:
                    if not re.search("CHAR|TEXT|CLOB", dtype, re.I) or PRIVATE.search(
                        re.sub(r"([a-z])([A-Z])", r"\1_\2", column)
                    ):
                        continue
                    field = quote(column)
                    values = db.execute(
                        f"SELECT DISTINCT {field} COLLATE BINARY FROM {quote(table)} "
                        f"WHERE {field} IS NOT NULL LIMIT ?",
                        (self.max_values + 1,),
                    )
                    vocab = []
                    for (v,) in values:
                        if (
                            not isinstance(v, str)
                            or len(v) > self.max_length
                            or not v.isprintable()
                            or "@" in v
                        ):
                            break
                        vocab.append(v)
                    else:
                        if len(vocab) > self.max_values:
                            continue
                        vocab = [v for v in vocab if v.strip()]
                        if vocab:
                            categories.append(
                                Category(
                                    table=table, column=column, values=sorted(vocab)
                                )
                            )
        return DatabaseCatalog(categories=categories)
