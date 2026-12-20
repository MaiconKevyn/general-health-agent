"""Post-hoc sensitivity to unambiguous SQLite spelling, never used by generation."""

import argparse
import csv
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from functools import lru_cache
from pathlib import Path

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from healthbench.database import connect
from healthbench.datasets import load
from healthbench.evaluation import equal, query
from healthbench.linking.profiler import quote
from healthbench.run import read
from .replay import replay
from .tables import ROOT, COMBINED_STUDY, csv_bytes


@lru_cache(maxsize=4096)
def unique_value(path, table, field, value):
    """Only replace a text literal if exactly one distinct stored spelling matches."""
    with closing(connect(path)) as db:
        columns = {
            r[0].lower()
            for r in db.execute("SELECT name FROM pragma_table_info(?)", (table,))
        }
        if field.lower() not in columns:
            return None
        column = quote(field)
        hits = db.execute(
            f"SELECT DISTINCT {column} COLLATE BINARY FROM main.{quote(table)} "
            f"WHERE typeof({column})='text' AND {column} COLLATE NOCASE=? LIMIT 2",
            (value,),
        ).fetchall()
        if len(hits) == 1 and hits[0][0] != value:
            return hits[0][0]
    return None


def respell(path, sql):
    """Use SQLGlot to locate literals, preserving all other source text."""
    if not re.search(r"=\s*'", sql) or re.search(r"\bcollate\b", sql, re.I):
        return sql
    edits = {}
    for scope in traverse_scope(sqlglot.parse_one(sql, read="sqlite")):
        sources = {k.lower(): v for k, v in scope.sources.items()}
        for eq in scope.find_all(exp.EQ):
            col, val = eq.this, eq.expression
            if not (
                isinstance(col, exp.Column)
                and isinstance(val, exp.Literal)
                and val.is_string
                and re.search("[a-zA-Z]", val.this)
            ):
                continue
            table = (
                sources.get(col.table.lower())
                if col.table
                else next(iter(sources.values()))
                if len(sources) == 1
                else None
            )
            if not isinstance(table, exp.Table) or table.db not in ("", "main"):
                continue
            start, end = val.meta.get("start"), val.meta.get("end")
            if (
                start is None
                or end is None
                or sql[start : end + 1] != "'" + val.this.replace("'", "''") + "'"
            ):
                continue
            stored = unique_value(path, table.name, col.name, val.this)
            if stored:
                edits[start, end] = "'" + stored.replace("'", "''") + "'"
    for (start, end), new in sorted(edits.items(), reverse=True):
        sql = sql[:start] + new + sql[end + 1 :]
    return sql


def run(runs, out):
    if out.exists():
        raise FileExistsError(out)
    replay(COMBINED_STUDY, runs, None, 4)
    folder = runs / "baseline-c3"
    with (folder / "cases.csv").open(newline="") as f:
        records = {r["key"]: r for r in csv.DictReader(f)}

    def one(case):
        status = records[case.key]["status"]
        row = dict(key=case.key, status=status, spelling="", parse_error=0)
        if status not in ("wrong_result", "correct_sql"):
            return row
        sql = read(folder / "predictions" / (case.key + ".json"))["sql"]
        try:
            test = respell(case.db, sql)
        except sqlglot.errors.SqlglotError:
            return dict(row, parse_error=1)
        if test != sql:
            gold = query(case, case.gold)
            try:
                row["spelling"] = int(equal(case, gold, query(case, test)))
            except (sqlite3.Error, ValueError, OverflowError):
                row["spelling"] = -1
        return row

    with ThreadPoolExecutor(4) as pool:
        items = [c for d in ("ehrsql", "spider", "bird") for c in load(d)]
        data = list(pool.map(one, items))
    with out.open("xb") as f:
        f.write(csv_bytes(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.runs, args.out)
