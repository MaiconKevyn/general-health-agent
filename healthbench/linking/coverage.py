"""Bounded, read-only, pairwise coverage checks for proposed equality joins."""

from collections import Counter
import sqlite3
import time

import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from .profiler import quote
from .. import conditional
from ..grounding import MAX_SQL_BYTES

MAX_EDGES = 4
BUDGET = 8
# Only side-local predicates, no arbitrary SQL functions or subqueries.
SAFE = (
    exp.Column,
    exp.Identifier,
    exp.Literal,
    exp.And,
    exp.Or,
    exp.Not,
    exp.Paren,
    exp.Neg,
    exp.Null,
    exp.Boolean,
    exp.Is,
    exp.Between,
    exp.In,
    exp.EQ,
    exp.NEQ,
    exp.GT,
    exp.GTE,
    exp.LT,
    exp.LTE,
    exp.Like,
    exp.Cast,
    exp.DataType,
    exp.Year,
    exp.Month,
    exp.Day,
)


def conjuncts(expr):
    if expr is None:
        return []
    return list(expr.flatten()) if isinstance(expr, exp.And) else [expr]


def predicates(scope, alias, names, unique, dialect):
    where = scope.expression.args.get("where")
    parts = conjuncts(where.this if where else None)
    kept = []
    for part in parts:
        if not all(isinstance(node, SAFE) for node in part.walk()):
            continue
        cols = list(part.find_all(exp.Column))
        if not cols or any(
            (
                col.table.casefold() != alias
                if col.table
                else col.name.casefold() not in unique
            )
            or col.name.casefold() not in names
            or col.db
            or col.catalog
            for col in cols
        ):
            continue
        kept.append("(" + part.sql(dialect=dialect, comments=False) + ")")
    return (" WHERE " + " AND ".join(kept) if kept else ""), len(kept), len(parts)


def edges(tree, schema, dialect):
    for scope in traverse_scope(tree):
        if not isinstance(scope.expression, exp.Select):
            continue
        physical = {}
        for alias, (_, source) in scope.selected_sources.items():
            if not (
                isinstance(source, exp.Table)
                and isinstance(source.this, exp.Identifier)
                and not source.catalog
                and source.db.lower() in ("", "main")
                and not source.alias_column_names
            ):
                continue
            if source.name.casefold() in schema:
                physical[alias.casefold()] = source.name.casefold()
        unique = set()
        if len(physical) == len(scope.selected_sources):
            counts = Counter(
                field for table in physical.values() for field in schema[table]
            )
            unique = {field for field, n in counts.items() if n == 1}
        for join in scope.expression.args.get("joins", []):
            if (
                join.side not in ("", "LEFT")
                or join.kind not in ("", "INNER", "OUTER")
                or join.method
            ):
                continue
            right = join.this.alias_or_name.casefold()
            if right not in physical:
                continue
            keys = []
            if (
                join.args.get("using")
                and len(scope.selected_sources) == 2
                and len(physical) == 2
            ):
                left = next(a for a in physical if a != right)
                keys = [
                    (left, k.name.casefold(), k.name.casefold())
                    for k in join.args["using"]
                ]
            else:
                for term in conjuncts(join.args.get("on")):
                    if not (
                        isinstance(term, exp.EQ)
                        and isinstance(term.left, exp.Column)
                        and isinstance(term.right, exp.Column)
                    ):
                        keys = []
                        break
                    a, b = term.left, term.right
                    if a.table.casefold() == right:
                        a, b = b, a
                    if (
                        b.table.casefold() != right
                        or a.table.casefold() == right
                        or a.table.casefold() not in physical
                        or a.db
                        or b.db
                        or a.catalog
                        or b.catalog
                    ):
                        keys = []
                        break
                    keys.append(
                        (a.table.casefold(), a.name.casefold(), b.name.casefold())
                    )
            if not keys or len({k[0] for k in keys}) != 1 or len(keys) > 4:
                continue
            left = keys[0][0]
            source, target = physical[left], physical[right]
            if any(
                x not in schema[source] or y not in schema[target] for _, x, y in keys
            ):
                continue
            ls, ln, total = predicates(scope, left, schema[source], unique, dialect)
            rs, rn, _ = predicates(scope, right, schema[target], unique, dialect)
            yield dict(
                source=source,
                target=target,
                left=left,
                right=right,
                src=[k[1] for k in keys],
                dst=[k[2] for k in keys],
                where_left=ls,
                where_right=rs,
                filters=ln + rn,
                partial=ln + rn < total or len(scope.selected_sources) > 2,
                outer=join.side == "LEFT",
                aggregate=bool(
                    scope.expression.args.get("group")
                    or any(e.find(exp.AggFunc) for e in scope.expression.expressions)
                ),
            )


def probe(edge, supplement=None):
    """Aggregate each side before joining to avoid materializing fan-out."""

    def grouped(table, alias, fields, filters):
        cols = ", ".join(
            f"{quote(alias)}.{quote(c)} AS k{i}" for i, c in enumerate(fields)
        )
        positions = ", ".join(str(i + 1) for i in range(len(fields)))
        return (
            f"(SELECT {cols}, COUNT(*) AS n FROM {quote(table)} AS {quote(alias)}"
            f"{filters} GROUP BY {positions})"
        )

    def link(alias):
        return " AND ".join(f"s.k{i}={alias}.k{i}" for i in range(len(edge["src"])))

    nonnull = " AND ".join(f"s.k{i} IS NOT NULL" for i in range(len(edge["src"])))
    src = grouped(edge["source"], edge["left"], edge["src"], edge["where_left"])
    dst = grouped(edge["target"], edge["right"], edge["dst"], edge["where_right"])
    missing = f"{nonnull} AND d.n IS NULL"
    extra = "0"
    suffix = ""
    if supplement:
        other = grouped(supplement, edge["right"], edge["dst"], "")
        suffix = f" LEFT JOIN {other} AS c ON {link('c')}"
        extra = f"SUM(CASE WHEN {missing} AND c.n=1 THEN s.n ELSE 0 END)"
    return f"""SELECT SUM(s.n),
        SUM(CASE WHEN NOT ({nonnull}) THEN s.n ELSE 0 END),
        SUM(CASE WHEN {missing} THEN s.n ELSE 0 END),
        SUM(CASE WHEN d.n>1 THEN s.n*(d.n-1) ELSE 0 END), {extra}
        FROM {src} AS s LEFT JOIN {dst} AS d ON {link("d")}{suffix}"""


def inspect(sql, ddl, execute, *, dialect="SQLite", public=(), errors=()):
    """The caller supplies the sandboxed runner. Never expose key values."""
    start = time.monotonic()
    report = dict(joins=0, checks=[], failures=0)
    if not sql or len(sql.encode()) > MAX_SQL_BYTES:
        return report
    schema = {
        t.casefold(): {c.casefold() for c, _ in fields}
        for t, fields in conditional.columns(ddl, dialect)
    }
    approved = {t.casefold() for t in public}
    try:
        trees = sqlglot.parse(sql, read=dialect.lower())
        if len(trees) != 1 or not isinstance(trees[0], exp.Query):
            return report
        tree = trees[0]
        report["joins"] = sum(1 for _ in tree.find_all(exp.Join))
        for edge in edges(tree, schema, dialect.lower()):
            if len(report["checks"]) + report["failures"] >= MAX_EDGES:
                break
            remaining = BUDGET - (time.monotonic() - start)
            if remaining <= 0:
                break
            target = edge["target"]
            supplement = next(
                (
                    t
                    for t in sorted(approved & schema.keys())
                    if t not in (edge["source"], target)
                    and target in approved
                    and not edge["where_right"]
                    and schema[t] == schema[target]
                    and len(schema[t]) >= 2
                ),
                None,
            )
            try:
                row = execute(probe(edge, supplement), min(4.0, remaining))[0]
            except (sqlite3.Error, ValueError, TimeoutError, OverflowError, *errors):
                report["failures"] += 1
                continue
            n, nulls, missing, extra, covered = (int(v or 0) for v in row)
            risks = []
            if missing:
                risks.append("unmatched_non_null")
            if extra and edge["aggregate"]:
                risks.append("aggregate_fanout")
            if nulls and not edge["outer"] and edge["aggregate"]:
                risks.append("inner_null_loss")
            report["checks"].append(
                dict(
                    source=edge["source"],
                    target=target,
                    source_keys=edge["src"],
                    target_keys=edge["dst"],
                    filters=edge["filters"],
                    partial=edge["partial"],
                    outer=edge["outer"],
                    rows=n,
                    nulls=nulls,
                    missing=missing,
                    extra=extra,
                    covered=covered,
                    supplement=supplement if covered else None,
                    risks=risks,
                )
            )
    except (sqlglot.errors.SqlglotError, RecursionError):
        report["failures"] += 1
    return report


def feedback(report):
    return [
        {
            k: r[k]
            for k in (
                "source",
                "target",
                "source_keys",
                "target_keys",
                "outer",
                "partial",
                "supplement",
                "risks",
            )
        }
        for r in report["checks"]
        if r["risks"]
    ]


def revise(client, model, job, draft, report):
    """One optional new plan with qualitative warnings. No counts or row samples."""
    risks = feedback(report)
    if not risks:
        return draft
    review = dict(
        draft_sql=draft["sql"],
        findings=risks,
        guide="Pairwise checks on physical tables with separable local filters only. "
        "Partial means other joins or filters were omitted. Reconsider each flagged "
        "join against the requested population and grain. A non-null orphan may be "
        "lost or unlabeled. A supplement is an authorized same-field catalog covering "
        "some missing keys. Verify meaning, prioritize the original and prevent duplicate "
        "keys before combining. Preserve intentional exclusions and valid one-to-many "
        "relationships. Preaggregate if needed. Do not infer mappings from code patterns. "
        "Keep the draft if justified. Return null SQL if the request cannot be supported.",
    )
    return conditional.predict(
        client, model, **dict(job, evidence=job["evidence"] | {"join_review": review})
    )
