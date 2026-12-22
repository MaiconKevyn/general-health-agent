"""Bounded structural alternatives for one SELECT scope at a time."""

from collections import Counter
import re

from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from .. import h11, h12
from . import conflicts
from .documentation import terms

FAMILIES = ("aggregate", "grain", "join")
LIMIT = 5
AGGS = (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max)
KEY = re.compile(r"(?:^|_)(?:id|key|code|codigo)(?:_|$)|Id$")


def physical(scope):
    return {
        alias: table.name
        for alias, (_, table) in scope.selected_sources.items()
        if isinstance(table, exp.Table)
        and isinstance(table.this, exp.Identifier)
        and not table.db
        and not table.catalog
    }


def candidates(scope, fields, graph, question):
    """Yield (family, host, argument, replacement) in stable order."""
    select = scope.expression
    tables = physical(scope)
    joins = select.args.get("joins", [])
    words = set(terms(question))
    keys = []
    for alias, table in tables.items():
        for key, freq in graph["grain"].items():
            t, name = key.split(".")
            if t.casefold() != table.casefold() or key not in fields:
                continue
            overlap = len(words & conflicts.tokens(key, fields[key]))
            if (
                KEY.search(name.lower())
                or name.endswith("Id")
                or (overlap and freq["pattern"] == "repeated")
            ):
                col = exp.column(name, table=alias, quoted=True)
                keys.append((-overlap, freq["pattern"] != "repeated", key, alias, col))
    keys.sort(key=lambda k: k[:-1])
    projected = [e.unalias() for e in select.expressions]
    simple = [e for e in projected if isinstance(e, exp.Column) and not e.is_star]
    group = select.args.get("group")
    aggregates = [
        a for a in select.find_all(exp.AggFunc) if a.find_ancestor(exp.Select) is select
    ]
    if (
        group
        and all(not v for k, v in group.args.items() if k != "expressions")
        and all(isinstance(e, exp.Column) for e in group.expressions)
    ):
        # Collapse hidden dimensions only when all remaining outputs are grouped
        # or aggregates. Preserve at least the projected grain.
        grouped = group.expressions
        for col in simple:
            if col not in grouped and all(
                c.table and col.table or len(scope.selected_sources) == 1
                for c in grouped
            ):
                if not any(c.name.casefold() == col.name.casefold() for c in grouped):
                    yield (
                        "grain",
                        select,
                        "group",
                        exp.Group(expressions=[e.copy() for e in [*grouped, col]]),
                    )
        if (
            all(isinstance(c, (exp.Column, exp.AggFunc)) for c in projected)
            and all(c in grouped for c in simple)
            and aggregates
            and not select.args.get("order")
        ):
            for c in grouped:
                if c not in simple:
                    rest = [e for e in grouped if e != c]
                    yield (
                        "grain",
                        select,
                        "group",
                        exp.Group(expressions=[e.copy() for e in rest])
                        if rest
                        else None,
                    )
    elif (
        not group
        and aggregates
        and simple
        and all(isinstance(c, (exp.Column, exp.AggFunc)) for c in projected)
    ):
        yield (
            "grain",
            select,
            "group",
            exp.Group(expressions=[e.copy() for e in simple]),
        )
    elif not group and not aggregates and simple and not select.args.get("qualify"):
        distinct = select.args.get("distinct")
        if distinct and not distinct.args.get("on"):
            yield "grain", select, "distinct", None
        elif not distinct and (
            joins
            or any(
                e.name.casefold() == k[2].split(".")[1].casefold()
                for k in keys
                for e in simple
            )
        ):
            yield "grain", select, "distinct", exp.Distinct()
    for agg in aggregates:
        if (
            not isinstance(agg, AGGS)
            or agg.find_ancestor(exp.Window)
            or agg.expressions
        ):
            continue
        if agg.find_ancestor(exp.Having, exp.Order):
            continue
        value = agg.this
        # Use the projection or its alias as host, never rewrite a nested predicate.
        host = agg.parent
        if not (
            host is select or (isinstance(host, exp.Alias) and host.parent is select)
        ):
            continue
        if isinstance(agg, exp.Count):
            if (
                isinstance(value, exp.Distinct)
                and len(value.expressions) == 1
                and isinstance(value.expressions[0], exp.Column)
            ):
                yield "grain", agg, "this", value.expressions[0]
            elif isinstance(value, exp.Column) and not value.is_star:
                yield "grain", agg, "this", exp.Distinct(expressions=[value.copy()])
                yield "aggregate", agg, "this", exp.Star()
            elif isinstance(value, exp.Star):
                for *_, col in keys[:3]:
                    yield "grain", agg, "this", exp.Distinct(expressions=[col])
                    if joins:
                        yield "aggregate", agg, "this", col
        if isinstance(value, exp.Column) and not value.is_star:
            # Keep the operand. Avoid numeric operations on unknown text fields.
            source = next(
                (
                    t
                    for a, t in tables.items()
                    if a.casefold() == value.table.casefold()
                ),
                None,
            )
            if not value.table and len(scope.selected_sources) == 1 and tables:
                source = next(iter(tables.values()))
            declared = next(
                (
                    f["declared"]
                    for k, f in fields.items()
                    if source and k.casefold() == f"{source}.{value.name}".casefold()
                ),
                "",
            )
            numeric = re.search(
                "INT|REAL|DECIMAL|NUMERIC|DOUBLE|FLOAT", declared.upper()
            )
            for op in AGGS:
                if isinstance(agg, op) or (op in (exp.Avg, exp.Sum) and not numeric):
                    continue
                yield (
                    "aggregate",
                    agg,
                    "function",
                    op(this=value.copy(), big_int=True)
                    if op is exp.Count
                    else op(this=value.copy()),
                )
    for join in joins:
        on = join.args.get("on")
        if (
            not on
            or join.side not in ("", "LEFT")
            or join.kind not in ("", "INNER", "OUTER")
            or join.method
        ):
            continue
        other = join.copy()
        other.set("kind", None)
        other.set("side", None if join.side else "LEFT")
        yield "join", join, "join", other
        if not isinstance(on, exp.EQ) or not all(
            isinstance(c, exp.Column) and c.table for c in (on.left, on.right)
        ):
            continue
        a, b = on.left.table, on.right.table
        if (
            a == b
            or a not in tables
            or b not in tables
            or join.this.alias_or_name not in (a, b)
        ):
            continue
        for edge in graph["edges"]:
            if edge["kind"] not in ("declared_lookup", "possible_lookup"):
                continue
            lt, lc = edge["left"].split(".")
            rt, rc = edge["right"].split(".")
            if (lt, rt) == (tables[b], tables[a]):
                lt, rt, lc, rc = rt, lt, rc, lc
            if (lt, rt) != (tables[a], tables[b]) or (lc.casefold(), rc.casefold()) == (
                on.left.name.casefold(),
                on.right.name.casefold(),
            ):
                continue
            condition = exp.EQ(
                this=exp.column(lc, table=a, quoted=True),
                expression=exp.column(rc, table=b, quoted=True),
            )
            yield "join", join, "on", condition


def alternatives(draft, dialect, facts, graph, question):
    if not draft:
        return "abstention", [], {}
    fields = conflicts.fields(facts)
    lang = dialect.lower()
    choices = []
    counts = Counter()
    relevant = set()
    try:
        tree = h11.query(draft, dialect)
        if tree is None:
            return "unparsed", [], {}
        nodes = {id(n): i for i, n in enumerate(tree.walk())}
        for block, scope in enumerate(traverse_scope(tree)):
            if (
                not isinstance(scope.expression, exp.Select)
                or scope.expression.args.get("windows")
                or any(
                    w.find_ancestor(exp.Select) is scope.expression
                    for w in scope.expression.find_all(exp.Window)
                )
            ):
                continue
            tables = physical(scope)
            for kind, node, part, change in candidates(scope, fields, graph, question):
                if counts[kind] >= LIMIT:
                    continue
                edited = tree.copy()
                target = next(
                    n for i, n in enumerate(edited.walk()) if i == nodes[id(node)]
                )
                if part in ("function", "join"):
                    before = target
                    after = change
                    target.replace(change.copy())
                else:
                    before = target.args.get(part)
                    after = change
                    target.set(part, change.copy() if change is not None else None)
                sql = edited.sql(dialect=lang)
                if edited == tree or any(x["sql"] == sql for x in choices):
                    continue
                if h11.query(sql, dialect) != edited:
                    continue

                def render(n):
                    return n.sql(dialect=lang) if n is not None else ""

                choices.append(
                    dict(
                        kind=kind,
                        scope=block,
                        part=part,
                        before=render(before),
                        after=render(after),
                        location=render(node)[:200],
                        sql=sql,
                    )
                )
                counts[kind] += 1
                for expr in (before, after):
                    if expr is None:
                        continue
                    for col in expr.find_all(exp.Column):
                        for alias, table in tables.items():
                            if col.table and alias.casefold() != col.table.casefold():
                                continue
                            if not col.table and len(scope.selected_sources) != 1:
                                continue
                            key = f"{table}.{col.name}".casefold()
                            relevant.update(k for k in fields if k.casefold() == key)
    except h12.PARSE_ERRORS:
        return "unparsed", [], {}
    trigger = "mixed" if len(counts) > 1 else next(iter(counts), "unchanged")
    return trigger, choices, {k: fields[k] for k in sorted(relevant)[:16]}
