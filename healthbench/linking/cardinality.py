"""Discover evidence about row grain and join multiplicity without storing values."""

from collections import Counter, defaultdict
from itertools import combinations
import re
import sqlite3

from . import relations
from .documentation import terms
from .induction import columns

IDENTIFIER = re.compile(r"(?:^|_)(?:id|key|code|codigo)(?:_|$)|Id$|ID$")


def constraints(db, names):
    """Preserve composite keys. Only single-field FKs are profiled as pairs."""
    primary = {}
    references = set()
    if isinstance(db, sqlite3.Connection):
        for table in names:
            pk = db.execute(
                "SELECT name FROM pragma_table_info(?) WHERE pk>0 ORDER BY pk", [table]
            ).fetchall()
            if pk:
                primary[table] = [row[0] for row in pk]
            groups = defaultdict(list)
            for i, target, left, right in db.execute(
                'SELECT id,"table","from","to" FROM pragma_foreign_key_list(?)', [table]
            ):
                groups[i].append((target, left, right))
            for group in groups.values():
                if len(group) == 1:
                    target, left, right = group[0]
                    if target in names and right:
                        references.add((f"{table}.{left}", f"{target}.{right}"))
    else:
        for (
            table,
            kind,
            cols,
            target,
            keys,
        ) in db.execute("""SELECT table_name,constraint_type,constraint_column_names,referenced_table,referenced_column_names
            FROM duckdb_constraints() WHERE schema_name='main' AND constraint_type IN ('PRIMARY KEY','FOREIGN KEY')""").fetchall():
            if table not in names:
                continue
            if kind == "PRIMARY KEY":
                primary[table] = list(cols)
            elif target in names and len(cols) == len(keys) == 1:
                references.add((f"{table}.{cols[0]}", f"{target}.{keys[0]}"))
    return primary, references


def multiplicity(left, right):
    common = left.keys() & right.keys()
    if len(common) < relations.MIN_SUPPORT:
        return "unknown"

    def side(freq):
        return "many" if any(freq[k] > 1 for k in common) else "one"

    return side(left) + "_to_" + side(right)


def discover(db, names):
    if columns(db, names) != names:
        raise ValueError("Schema drift")
    allowed = {
        t: cols
        for t, cols in sorted(names.items())[: relations.MAX_TABLES]
        if "." not in t
    }
    pk, refs = constraints(db, allowed)
    keys = {f"{t}.{c}" for t, cols in pk.items() for c in cols}
    keys.update(k for edge in refs for k in edge)
    groups = defaultdict(list)
    stats = {}
    samples = {}
    remaining = relations.MAX_COLUMNS
    for t, cols in allowed.items():
        cols = [c for c in cols if "." not in c][: min(remaining, relations.MAX_FIELDS)]
        if not cols:
            continue
        remaining -= len(cols)
        rows, partial = relations.sample(db, t, cols)
        if not rows:
            continue
        for c, values in zip(cols, zip(*rows, strict=True), strict=True):
            key = f"{t}.{c}"
            counts = Counter(x for x in values if x is not None)
            if counts.total() < relations.MIN_SUPPORT or len(counts) < 2:
                continue
            samples[key] = counts
            stats[key] = dict(
                pattern="repeated" if len(counts) < counts.total() else "distinct",
                scope="prefix" if partial else "snapshot",
            )
            if IDENTIFIER.search(c) or IDENTIFIER.search(c.lower()):
                keys.add(key)
            if c.casefold() not in ("key", "id") and not relations.LABEL.search(c):
                groups[c.casefold()].append(key)
    edges = []

    def add(a, b, basis):
        observed = multiplicity(samples.get(a, Counter()), samples.get(b, Counter()))
        if observed == "unknown" and basis != "foreign_key":
            return
        edges.append(
            dict(
                left=a,
                right=b,
                basis=basis,
                observed=observed,
                scope="snapshot"
                if all(stats.get(k, {}).get("scope") == "snapshot" for k in (a, b))
                else "prefix_or_missing",
            )
        )

    for a, b in sorted(refs):
        add(a, b, "foreign_key")
    for group in groups.values():
        for a, b in combinations(group, 2):
            if (
                (a, b) not in refs
                and (b, a) not in refs
                and a.split(".")[0] != b.split(".")[0]
                and (
                    a in keys
                    or b in keys
                    or stats[a]["pattern"] == "distinct"
                    or stats[b]["pattern"] == "distinct"
                )
            ):
                add(a, b, "name_overlap")
    return dict(primary=pk, edges=edges, fields=stats, keys=sorted(keys))


def select(profile, entries, question):
    """Rank links by retrieved fields and lexical evidence, never by case labels."""
    fields = profile["fields"]
    tokens = set(terms(question))
    tables = Counter(k.split(".")[0] for k in entries)

    def rank(k):
        table = k.split(".")[0]
        return (
            5 * int(k in entries)
            + min(tables[table], 3)
            + len(tokens.intersection(terms(k)))
        )

    def priority(edge):
        a, b = edge["left"], edge["right"]
        return (
            -min(rank(a), rank(b)),
            -rank(a) - rank(b),
            edge["basis"] != "foreign_key",
            a,
            b,
        )

    links = sorted(profile["edges"], key=priority)[:8]
    targets = set(entries) | set(profile["keys"])
    targets.update(e[k] for e in links for k in ("left", "right"))
    selected = sorted(targets & fields.keys(), key=lambda k: (-rank(k), k))[:12]
    primary = sorted(profile["primary"], key=lambda k: (-rank(k), k))[:6]
    return dict(
        primary_keys={k: profile["primary"][k] for k in primary},
        field_patterns={k: fields[k] for k in selected},
        links=links,
    )
