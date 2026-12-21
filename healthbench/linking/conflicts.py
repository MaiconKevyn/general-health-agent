"""Identify competing field roles in physical, unambiguous predicate references."""

from collections import defaultdict
import re

from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope

from .. import conditional, h11, h12
from .documentation import terms

LIMIT = 4


def meaning(fact):
    return fact.get("confirmed") or fact.get("documented") or fact.get("inferred", "")


def fields(facts):
    """Keep only the strongest meaning. Field names must be unambiguous."""
    result = {}
    for key, fact in facts.items():
        if key.count(".") != 1 or fact.get("declared") == "table":
            continue
        value = {k: v for k, v in fact.items() if k in ("declared", "observed")}
        for source in ("confirmed", "documented", "inferred"):
            if fact.get(source):
                value[source] = fact[source]
                break
        result[key] = value
    return result


def references(tree, facts):
    """Group predicate occurrences by scope and alias, excluding join keys."""
    names = {k.casefold(): k for k in facts}
    groups = defaultdict(list)
    for block, scope in enumerate(traverse_scope(tree)):
        if not isinstance(scope.expression, exp.Select):
            continue
        for col in scope.columns:
            predicate = col.find_ancestor(exp.Where, exp.Having, exp.Qualify)
            if (
                predicate is None
                or predicate.parent is not scope.expression
                or col.find_ancestor(exp.Select) is not scope.expression
            ):
                continue
            if col.db or col.catalog or not isinstance(col.this, exp.Identifier):
                continue
            if (
                isinstance(col.parent, exp.EQ)
                and isinstance(col.parent.left, exp.Column)
                and isinstance(col.parent.right, exp.Column)
            ):
                continue
            sources = [
                (a, s)
                for a, s in scope.selected_sources.items()
                if not col.table or a.casefold() == col.table.casefold()
            ]
            if len(sources) != 1:
                continue
            alias, (_, src) = sources[0]
            if not isinstance(src, exp.Table) or src.db or src.catalog:
                continue
            key = names.get(f"{src.name}.{col.name}".casefold())
            meta = col.this.meta
            if key and "start" in meta and "end" in meta:
                groups[block, alias, key].append((meta["start"], meta["end"] + 1))
    return groups


def tokens(key, fact):
    name = re.sub(r"([a-z])([A-Z])", r"\1 \2", key.split(".")[-1])
    return set(terms(name + " " + meaning(fact)))


def family(key, fact):
    kind = fact["declared"].casefold().split("(")[0].strip()
    if kind.startswith(("date", "time")) or re.search(
        r"\b(date|datetime|timestamp|data)\b", meaning(fact), re.I
    ):
        return "time"
    return kind


def detect(job, facts):
    """Search only same-table alternatives. Never consume predictions from an evaluator."""
    draft = job["draft"]
    if draft is None:
        return "abstention", []
    try:
        tree = h11.query(draft, job["dialect"])
        if tree is None:
            return "unparsed", []
        facts = fields(facts)
        refs = references(tree, facts)
    except h12.PARSE_ERRORS:
        return "unparsed", []
    words = set(terms(job["question"]))
    temporal = conditional.temporal_question(job["question"])
    candidates = []
    for (block, alias, current), spans in refs.items():
        table = current.split(".")[0]
        kind = family(current, facts[current])
        matched = words & tokens(current, facts[current])
        for key, fact in facts.items():
            if (
                key.split(".")[0] != table
                or (block, alias, key) in refs
                or not meaning(fact)
                or family(key, fact) != kind
            ):
                continue
            trusted = bool(fact.get("documented") or fact.get("confirmed"))
            preferred = words & tokens(key, fact)
            stronger = len(preferred) > len(matched)
            # A date convention needs a trusted alternative. Inferred descriptions
            # can flag an explicit question cue but cannot authorize an edit alone.
            if kind == "time" and temporal and trusted:
                reason = "calendar"
            elif stronger:
                reason = "role"
            else:
                continue
            row = dict(
                current=current,
                alternative=key,
                reason=reason,
                issue="time" if kind == "time" else "filter",
                spans=[list(span) for span in sorted(set(spans))],
            )
            rank = (
                not trusted,
                not stronger,
                reason != "calendar",
                -len(preferred),
                key,
                current,
                block,
                alias,
            )
            candidates.append((rank, row))
    chosen = [r for _, r in sorted(candidates, key=lambda item: item[0])[:LIMIT]]
    return (chosen[0]["reason"] if chosen else "aligned"), chosen
