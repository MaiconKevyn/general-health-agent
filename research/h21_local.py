"""Local gate for H.21. The adapter supplies a bounded read-only executor."""

from collections import Counter
import sqlite3

from sqlglot import exp
from healthbench import h11, h12


def structure(tree):
    """Private comparable AST features, never raw data or evaluator hints."""
    blocks = list(tree.find_all(exp.Select))
    return {
        "source": list(tree.find_all(exp.Table)),
        "join": list(tree.find_all(exp.Join)),
        "filter": [b.args.get("where") for b in blocks],
        "aggregation": list(
            tree.find_all(exp.Group, exp.Having, exp.AggFunc, exp.Distinct)
        ),
        "projection": [b.expressions for b in blocks],
        "ranking": list(tree.find_all(exp.Order, exp.Limit, exp.Offset, exp.Window)),
        "set": [type(x).__name__ for x in tree.find_all(exp.SetOperation)],
    }


def band(rows):
    return "empty" if not rows else "single" if len(rows) == 1 else "multiple"


def describe(tree, rows, facts):
    fields = {c.name.casefold() for c in tree.find_all(exp.Column)}
    tables = {t.name.casefold() for t in tree.find_all(exp.Table)}
    schema = {
        k: v["declared"]
        for k, v in facts.items()
        if k.count(".") == 1
        and k.split(".")[0].casefold() in tables
        and k.split(".")[1].casefold() in fields
        and "declared" in v
    }
    return dict(
        schema=schema, cardinality=band(rows), ordered=bool(tree.args.get("order"))
    )


def compare(base, other, dialect, facts, execute):
    if not base:
        return dict(route="base_abstention")
    if not other:
        return dict(route="other_abstention")
    if base == other:
        return dict(route="identical")
    try:
        trees = [h11.query(sql, dialect) for sql in (base, other)]
        if None in trees:
            return dict(route="unparsed")
        left, right = map(structure, trees)
        differences = [k for k in left if left[k] != right[k]]
    except h12.PARSE_ERRORS:
        return dict(route="unparsed")
    rows = []
    for which, sql in (("other", other), ("base", base)):
        try:
            rows.append(execute(sql))
        except Exception as exc:
            if (
                not isinstance(
                    exc, (sqlite3.Error, TimeoutError, OverflowError, ValueError)
                )
                and type(exc).__module__ not in ("duckdb", "_duckdb")
                and str(exc) != "Query interrupted"
            ):
                raise
            return dict(route=which + "_error")
    b, a = rows
    ordered = any(t.args.get("order") for t in trees)
    if a == b or (not ordered and Counter(map(tuple, a)) == Counter(map(tuple, b))):
        return dict(route="equal")
    if not differences:
        return dict(route="unclassified")
    return dict(
        route="review",
        differences=differences,
        signals=[describe(t, r, facts) for t, r in zip(trees, (a, b), strict=True)],
    )
