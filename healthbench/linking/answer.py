"""Bounded output edits. Never infer which columns a question asks for from width."""

import re

from sqlglot import exp
from sqlglot.optimizer.scope import Scope, traverse_scope

from .. import h11, h12

KINDS = ("append", "drop", "swap")
LIMIT = 6
MEASURES = (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max)
LABEL = {"title", "name", "label", "description", "nome", "descricao", "titulo"}
KEY = {"id", "code", "key", "codigo"}


def role(name):
    words = set(re.split(r"\W+|_", name.casefold()))
    if words & KEY:
        return "identifier"
    if words & LABEL:
        return "label"
    if words & {"unit", "units", "uom", "unidade"}:
        return "unit"
    return "unknown"


def resolve(scope, column):
    sources = [
        src
        for alias, (_, src) in scope.selected_sources.items()
        if not column.table or column.table.casefold() == alias.casefold()
    ]
    return sources[0] if len(sources) == 1 else None


def field(source, name):
    if (
        not isinstance(source, Scope)
        or source.outer_columns
        or not isinstance(source.expression, exp.Select)
    ):
        return None
    matches = [
        v
        for v in source.expression.expressions
        if v.alias_or_name.casefold() == name.casefold()
    ]
    return matches[0] if len(matches) == 1 else None


def describe(scope, node, dialect):
    path = []
    hint = "unknown"
    for _ in range(8):
        path.append(node.sql(dialect=dialect))
        value = node.unalias()
        if isinstance(value, exp.Window):
            hint = "window"
            break
        if value.find(*MEASURES):
            hint = "measure"
            break
        if not isinstance(value, exp.Column):
            break
        hint = role(value.name)
        source = resolve(scope, value)
        if isinstance(source, exp.Table):
            path.append(f"{source.name}.{value.name}")
            break
        node = field(source, value.name)
        if node is None:
            break
        scope = source
    return dict(origin=path, hint=hint)


def protected(select):
    if select.args.get("distinct") or any(v.is_star for v in select.expressions):
        return True
    for key in ("order", "group"):
        clause = select.args.get(key)
        if clause and (
            clause.args.get("all")
            or clause.args.get("expressions") is None
            or any(
                isinstance(item.unnest(), exp.Literal) or item.sql().upper() == "ALL"
                for item in (
                    e.this if isinstance(e, exp.Ordered) else e
                    for e in clause.expressions
                )
            )
        ):
            return True
    return bool(select.find(exp.Explode, exp.Unnest))


def ranking(scope):
    """Yield an exposed metric or forward a single hidden key through a private CTE."""
    select = scope.expression
    order = select.args.get("order")
    if order and select.args.get("group"):
        for item in order.expressions:
            if isinstance(item.this, MEASURES):
                yield item.this, None
    if (
        len(scope.selected_sources) != 1
        or select.args.get("group")
        or any(v.find(exp.AggFunc) for v in select.expressions)
    ):
        return
    alias, (_, source) = next(iter(scope.selected_sources.items()))
    if (
        not isinstance(source, Scope)
        or not isinstance(source.expression, exp.Select)
        or source.outer_columns
    ):
        return
    inner = source.expression
    for node in inner.expressions:
        win = node.unalias()
        if not isinstance(win, exp.Window) or not isinstance(
            win.this, (exp.DenseRank, exp.Rank, exp.RowNumber)
        ):
            continue
        if not win.args.get("order") or not any(
            c.name.casefold() == node.alias.casefold() for c in scope.columns
        ):
            continue
        for item in win.args["order"].expressions:
            key = item.this
            if (
                not isinstance(key, exp.Column)
                or describe(source, key, None)["hint"] != "measure"
            ):
                continue
            exposed = next((v for v in inner.expressions if v.unalias() == key), None)
            if exposed is not None:
                yield exp.column(exposed.alias_or_name, table=alias, quoted=True), None
            elif (
                isinstance(inner.parent, exp.CTE)
                and sum(
                    t.name.casefold() == inner.parent.alias.casefold()
                    for t in select.find_all(exp.Table)
                )
                == 1
                and not protected(inner)
                and not inner.args.get("group")
                and not any(
                    c.name.casefold() == key.name.casefold() for c in scope.columns
                )
                and field(source, key.name) is None
                and not any(
                    v.alias_or_name.casefold() == key.name.casefold()
                    for v in inner.expressions
                )
            ):
                yield (
                    exp.column(key.name, table=alias, quoted=True),
                    (inner.parent.alias, key),
                )


def candidates(scope, columns):
    select = scope.expression
    expressions = select.expressions
    names = {e.name.casefold() for e in expressions} | {
        e.alias_or_name.casefold() for e in expressions
    }
    for value, forward in ranking(scope):
        if value.name.casefold() not in names and all(
            e.unalias() != value for e in expressions
        ):
            yield "append", len(expressions), value, forward
    for i, node in enumerate(expressions):
        value = node.unalias()
        if node.alias and any(
            c.name.casefold() == node.alias.casefold()
            for c in select.find_all(exp.Column)
            if c.find_ancestor(exp.Alias) is not node
        ):
            continue
        if (
            len(expressions) > 1
            and isinstance(value, (exp.Column, *MEASURES))
            and (
                isinstance(value, exp.Column)
                or select.args.get("group")
                or any(
                    isinstance(v.unalias(), MEASURES)
                    for v in expressions
                    if v is not node
                )
            )
        ):
            yield "drop", i, None, None
        if (
            not isinstance(value, exp.Column)
            or select.args.get("group")
            or any(e.find(exp.AggFunc) for e in expressions)
            or role(value.name) not in ("identifier", "label")
        ):
            continue
        table = resolve(scope, value)
        if not isinstance(table, exp.Table) or table.db or table.catalog:
            continue
        siblings = columns.get(table.name.casefold(), [])
        for name in sorted(siblings, key=lambda k: role(k) != "label"):
            if name.casefold() in names or role(name) not in ("identifier", "label"):
                continue
            if role(value.name) == role(name) == "identifier":
                continue
            replacement = value.copy()
            replacement.set("this", exp.to_identifier(name, quoted=True))
            if not value.table:
                alias = next(iter(scope.selected_sources))
                replacement.set("table", exp.to_identifier(alias, quoted=True))
            yield "swap", i, replacement, None


def inspect(draft, dialect, columns):
    if draft is None:
        return "abstention", [], []
    dialect = dialect.lower()
    try:
        tree = h11.query(draft, dialect)
        if not isinstance(tree, exp.Select) or protected(tree):
            return "ineligible", [], []
        root = traverse_scope(tree)[-1]
        outputs = [describe(root, e, dialect) for e in tree.expressions]
        choices = []
        seen = set()
        for kind, i, value, forward in candidates(
            root, {k.casefold(): v for k, v in columns.items()}
        ):
            edited = tree.copy()
            if forward:
                alias, key = forward
                ctes = [c for c in edited.find_all(exp.CTE) if c.alias == alias]
                if len(ctes) != 1:
                    continue
                ctes[0].this.append("expressions", key.copy())
            if kind == "append":
                edited.append("expressions", value.copy())
            elif kind == "drop":
                edited.expressions[i].pop()
            else:
                edited.expressions[i].replace(value.copy())
            sql = edited.sql(dialect=dialect)
            if sql in seen or h11.query(sql, dialect) != edited:
                continue
            seen.add(sql)
            after = (
                describe(traverse_scope(edited)[-1], edited.expressions[i], dialect)
                if value is not None
                else None
            )
            choices.append(dict(kind=kind, position=i + 1, after=after, sql=sql))
            if len(choices) >= LIMIT:
                break
        return "review" if choices else "no_edit", choices, outputs
    except h12.PARSE_ERRORS:
        return "unparsed", [], []
