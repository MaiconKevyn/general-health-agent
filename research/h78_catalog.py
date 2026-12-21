"""Schema metadata adapters. Read only pinned schema entries, never question hints."""

import csv
from io import StringIO
import json
from zipfile import ZipFile

from healthbench.prepare import RAW, FILES, digest


def public(name):
    path = RAW / (name + ".zip")
    if digest(path) != FILES[path.name][1]:
        raise ValueError("Schema archive drift")
    with ZipFile(path) as z:
        if name == "spider":
            return {
                r["db_id"]: labels(r)
                for r in json.loads(z.read("spider_data/tables.json"))
            }
        if name != "bird":
            raise ValueError("Unknown catalog")
        docs = {}
        for member in sorted(z.namelist()):
            parts = member.split("/")
            if (
                len(parts) != 6
                or parts[:3] != ["minidev", "MINIDEV", "dev_databases"]
                or parts[4] != "database_description"
                or not member.endswith(".csv")
            ):
                continue
            raw = z.read(member)
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252", errors="replace")
            table = parts[-1][:-4].casefold()
            docs.setdefault(parts[3], {})[table] = {
                row["original_column_name"].strip().casefold(): (
                    row["column_description"] or row["column_name"] or ""
                ).strip()
                for row in csv.DictReader(StringIO(text))
                if row.get("original_column_name")
            }
        return docs


def labels(row):
    tables = row["table_names_original"]
    data = {t.casefold(): {} for t in tables}
    for (i, c), (j, label) in zip(
        row["column_names_original"], row["column_names"], strict=True
    ):
        if i != j:
            raise ValueError("Misaligned schema labels")
        if i >= 0:
            data[tables[i].casefold()][c.casefold()] = label
    return data


def external(source, names):
    return dict(
        tables={
            t: dict(
                columns={
                    c: source.get(t.casefold(), {}).get(c.casefold(), "") for c in cols
                }
            )
            for t, cols in names.items()
        }
    )
