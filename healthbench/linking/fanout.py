"""Detect repetition of physical rows inside the filtered input to a SELECT."""

from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from .. import h11, h12
from .structural import physical

MAX_PROBES = 3
MAX_EDITS = 5
TIMEOUT = 2.0
MARKER = "__gha_source_ordinal"
KINDS = ("exists", "entity", "projection")


def eligible(scope):
    q = scope.expression
    if not isinstance(q, exp.Select) or not q.args.get("joins"):
        return False
    tables = physical(scope)
    group = q.args.get("group")
    if (
        not 2 <= len(tables) <= 5
        or len(tables) != len(q.args["joins"]) + 1
        or q.args.get("distinct")
        or q.args.get("qualify")
        or q.args.get("having")
        or q.find(exp.Window, exp.Subquery, exp.With, exp.Filter)
        or len(list(q.find_all(exp.Select))) != 1
        or any(
            c.name.lower() in {"rowid", "_rowid_", "oid", MARKER}
            for c in q.find_all(exp.Column)
        )
        or any(
            j.side not in ("", "LEFT")
            or j.kind not in ("", "INNER", "OUTER")
            or j.method
            or not j.args.get("on")
            for j in q.args["joins"]
        )
        or any(
            t.args.get("alias") and t.args["alias"].columns
            for t in q.find_all(exp.Table)
        )
        or (
            group
            and (
                any(v for k, v in group.args.items() if k != "expressions")
                or not all(isinstance(c, exp.Column) for c in group.expressions)
            )
        )
    ):
        return False
    # A probe runs outside the parent scope. Never reinterpret correlated references.
    if any(c.table and c.table not in tables for c in q.find_all(exp.Column)):
        return False
    if scope.parent and any(not c.table for c in q.find_all(exp.Column)):
        return False
    return True


def sensitive(q):
    return [
        a
        for a in q.find_all(exp.Count, exp.Sum, exp.Avg)
        if not isinstance(a.this, exp.Distinct)
    ]


def probe(scope, lang):
    """One bit per alias. Number rows BEFORE the join, even for keyless tables."""
    q = scope.expression.copy()
    aliases = list(physical(scope))
    for key in ("limit", "offset", "order"):
        q.set(key, None)
    if not q.find(exp.AggFunc):
        q.set(
            "group", exp.Group(expressions=[e.unalias().copy() for e in q.expressions])
        )
    flags = []
    for alias, table in zip(
        aliases, [q.args["from_"].this, *(j.this for j in q.args["joins"])], strict=True
    ):
        if not isinstance(table, exp.Table) or table.alias_or_name != alias:
            raise ValueError("Unexpected join source")
        src = table.copy()
        src.set("alias", None)
        numbered = exp.select(
            "*", exp.alias_(exp.Window(this=exp.RowNumber()), MARKER)
        ).from_(src)
        table.replace(numbered.subquery(alias=exp.to_identifier(alias, quoted=True)))
        marker = exp.column(MARKER, table=alias, quoted=True)
        # COUNT ignores the null-extended side of an outer join.
        repeated = exp.GT(
            this=exp.Count(this=marker.copy()),
            expression=exp.Count(this=exp.Distinct(expressions=[marker])),
        )
        flags.append(
            exp.alias_(
                exp.Case()
                .when(repeated, exp.Literal.number(1))
                .else_(exp.Literal.number(0)),
                f"f{len(flags)}",
            )
        )
    q.set("expressions", flags)
    outer = exp.select(
        *(exp.Max(this=exp.column(f"f{i}")) for i in range(len(flags)))
    ).from_(q.subquery("groups_checked"))
    return outer.sql(dialect=lang), aliases


def semijoin(q, alias):
    """A matching table used only for existence can be moved under EXISTS."""
    joins = q.args["joins"]
    if (
        len(joins) != 1
        or joins[0].side
        or any(not c.table for c in q.find_all(exp.Column))
    ):
        return None
    if any(not isinstance(s.parent, exp.Count) for s in q.find_all(exp.Star)):
        return None
    other = joins[0].this
    source = q.args["from_"].this
    if source.alias_or_name != alias:
        source, other = other, source
    edited = q.copy()
    edited.set("joins", None)
    edited.set("from_", exp.From(this=source.copy()))
    edited.set("where", None)
    if any(c.table != alias for c in edited.find_all(exp.Column)):
        return None
    condition = joins[0].args["on"].copy()
    if q.args.get("where"):
        condition = exp.and_(condition, q.args["where"].this.copy())
    inner = exp.select("1").from_(other.copy()).where(condition)
    return edited.where(exp.Exists(this=inner))


def edits(q, repeated, lang):
    for alias in repeated:
        replacement = semijoin(q, alias)
        if replacement is not None:
            yield "exists", alias, replacement
    if (
        not q.find(exp.AggFunc)
        and not q.args.get("group")
        and all(
            isinstance(x.unalias(), exp.Column) and not x.is_star for x in q.expressions
        )
    ):
        yield "projection", "projected tuple", q.distinct()
    # Alter a single plain count. Replacing a count inside a rate or a window
    # would also require reasoning about the denominator and ordering.
    if len(list(q.find_all(exp.AggFunc))) != 1:
        return
    for i, e in enumerate(q.expressions):
        a = e.unalias()
        if not isinstance(a, exp.Count) or a.expressions:
            continue
        keys = []
        if (
            isinstance(a.this, exp.Column)
            and a.this.table in repeated
            and not a.this.is_star
        ):
            keys = [a.this]
        elif isinstance(a.this, exp.Star) and not any(j.side for j in q.args["joins"]):
            for j in q.args["joins"]:
                for eq in j.args["on"].find_all(exp.EQ):
                    if (
                        isinstance(eq.left, exp.Column)
                        and isinstance(eq.right, exp.Column)
                        and eq.left.table != eq.right.table
                    ):
                        keys.extend(
                            c for c in (eq.left, eq.right) if c.table in repeated
                        )
        for key in keys:
            edited = q.copy()
            edited.expressions[i].unalias().set(
                "this", exp.Distinct(expressions=[key.copy()])
            )
            yield "entity", key.sql(dialect=lang), edited


def inspect(sql, dialect, execute):
    """execute is a bounded read-only adapter. Keep all rows and counts local."""
    stats = dict(probes=0, failures=0, positive=0)
    if not sql:
        return "abstention", [], stats
    lang = dialect.lower()
    choices = []
    try:
        tree = h11.query(sql, dialect)
        if tree is None:
            return "unparsed", [], stats
        for block, scope in enumerate(traverse_scope(tree)):
            if stats["probes"] >= MAX_PROBES or len(choices) >= MAX_EDITS:
                break
            if not eligible(scope):
                continue
            q = scope.expression
            if not sensitive(q) and (
                q.find(exp.AggFunc)
                or q.args.get("group")
                or any(
                    not isinstance(x.unalias(), exp.Column) or x.is_star
                    for x in q.expressions
                )
            ):
                continue
            query, aliases = probe(scope, lang)
            stats["probes"] += 1
            try:
                rows = execute(query, TIMEOUT)
            except (TimeoutError, ValueError, RuntimeError, OverflowError):
                rows = None
            if (
                not rows
                or len(rows) != 1
                or len(rows[0]) != len(aliases)
                or any(v not in (None, 0, 1) for v in rows[0])
            ):
                stats["failures"] += 1
                continue
            repeated = [a for a, v in zip(aliases, rows[0], strict=True) if v == 1]
            if not repeated:
                continue
            stats["positive"] += 1
            for kind, target, edit in edits(q, repeated, lang):
                if len(choices) >= MAX_EDITS:
                    break
                changed = tree.copy()
                node = list(traverse_scope(changed))[block].expression
                if node is changed:
                    changed = edit
                else:
                    node.replace(edit)
                text = changed.sql(dialect=lang)
                if (
                    any(c["sql"] == text for c in choices)
                    or h11.query(text, dialect) != changed
                ):
                    continue
                choices.append(
                    dict(
                        kind=kind,
                        scope=block,
                        target=target,
                        repeated=repeated,
                        sql=text,
                    )
                )
    except h12.PARSE_ERRORS:
        return "unparsed", [], stats
    if choices:
        return "review", choices, stats
    if stats["positive"]:
        return "no_edit", [], stats
    if stats["failures"]:
        return "inconclusive", [], stats
    return "clear" if stats["probes"] else "ineligible", [], stats
