"""Bounded, qualitative tests of physical columns, with no model SQL execution."""

import sqlite3
import threading
import time

from .profiler import quote

KINDS = ("grain", "dependency", "join", "order")
LIMIT = 20000
MAX_TESTS = 4
MIN_SUPPORT = 10


def resolve(test, names):
    """Accept only physical tables/columns from the authorized catalog."""
    if not isinstance(test, dict) or set(test) != {
        "kind",
        "table",
        "column",
        "other_table",
        "other_column",
    }:
        return None
    if not all(isinstance(v, str) for v in test.values()):
        return None
    k, t, c, u, d = (
        test[key] for key in ("kind", "table", "column", "other_table", "other_column")
    )
    if k not in KINDS or t not in names or c not in names[t]:
        return None
    if k == "grain":
        return (k, t, c, "", "") if not u and not d else None
    u = u or t
    if (
        u not in names
        or d not in names[u]
        or (t == u and c == d)
        or ((k == "join") != (u != t))
    ):
        return None
    return k, t, c, u, d


def aggregate(db, key):
    kind, t, c, u, d = key
    extra = f", {quote(d)} AS y" if kind in ("order", "dependency") else ""
    left = f"SELECT {quote(c)} AS x{extra} FROM main.{quote(t)} LIMIT {LIMIT + 1}"
    sql = f"WITH src AS ({left}) "
    if kind == "grain":
        sql += "SELECT count(*),count(x),count(distinct x) FROM src"
        n, m, v = db.execute(sql).fetchone()
        if m < MIN_SUPPORT:
            return None
        return dict(
            sample=n > LIMIT,
            nulls=m < n,
            non_null_key="repeated" if v < m else "unique_in_sample",
        )
    if kind == "join":
        sql += f""", target AS (SELECT {quote(d)} AS y FROM main.{quote(u)} LIMIT {LIMIT + 1}),
        freq AS (SELECT y,count(*) AS mult FROM target WHERE y IS NOT NULL GROUP BY y)
        SELECT (SELECT count(*) FROM src),(SELECT count(*) FROM target),
          count(x),count(mult),max(mult)
        FROM src LEFT JOIN freq ON x=y"""
        n, m, p, matched, mult = db.execute(sql).fetchone()
        if min(m, p) < MIN_SUPPORT:
            return None
        return dict(
            source_sample=n > LIMIT,
            target_sample=m > LIMIT,
            missing_target="unknown" if m > LIMIT and matched < p else matched < p,
            multiple_targets_observed=bool(mult and mult > 1),
            overlap_observed=matched > 0,
        )
    if kind == "dependency":
        sql += """ , groups_ AS (SELECT x,count(*) AS n,count(DISTINCT y) AS variants
                   FROM src WHERE x IS NOT NULL AND y IS NOT NULL GROUP BY x)
                   SELECT (SELECT count(*) FROM src),count(*),max(variants) FROM groups_ WHERE n>1"""
        n, m, v = db.execute(sql).fetchone()
        if m < MIN_SUPPORT:
            return None
        return dict(sample=n > LIMIT, multiple_values_per_key_observed=v > 1)
    sql += """SELECT (SELECT count(*) FROM src),count(*),
            max(CASE WHEN x<y THEN 1 ELSE 0 END),max(CASE WHEN x>y THEN 1 ELSE 0 END)
            FROM src WHERE x IS NOT NULL AND y IS NOT NULL"""
    n, m, lt, gt = db.execute(sql).fetchone()
    if m < MIN_SUPPORT:
        return None
    return dict(
        sample=n > LIMIT,
        observed_order="mixed"
        if lt and gt
        else "left_le_right"
        if lt
        else "left_ge_right"
        if gt
        else "equal",
    )


def inspect(db, names, tests):
    """Use a dedicated read-only connection, no rows or errors in returned evidence."""
    start = time.monotonic()
    seen = set()
    facts = []
    rejected = failed = sparse = 0
    sqlite = isinstance(db, sqlite3.Connection)
    errors = (sqlite3.Error,)
    if not sqlite:
        import duckdb

        errors = (duckdb.Error,)
    for test in tests[:MAX_TESTS]:
        key = resolve(test, names)
        if not key or key in seen:
            rejected += 1
            continue
        seen.add(key)
        remaining = min(2.0, start + 6 - time.monotonic())
        if remaining <= 0:
            failed += 1
            continue
        timer = None
        if sqlite:
            deadline = time.monotonic() + remaining
            db.set_progress_handler(lambda end=deadline: time.monotonic() > end, 5000)
        else:
            timer = threading.Timer(remaining, db.interrupt)
            timer.start()
        try:
            obs = aggregate(db, key)
        except errors:
            failed += 1
            continue
        finally:
            if timer:
                timer.cancel()
                timer.join()
            else:
                db.set_progress_handler(None, 0)
        if obs is None:
            sparse += 1
            continue
        k, t, c, u, d = key
        facts.append(
            dict(kind=k, left=[t, c], right=[u, d] if u else None, observations=obs)
        )
    return dict(
        facts=facts,
        requested=len(tests),
        rejected=rejected + max(0, len(tests) - MAX_TESTS),
        failed=failed,
        sparse=sparse,
        elapsed_s=round(time.monotonic() - start, 4),
    )
