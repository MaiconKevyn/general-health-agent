"""Project an authorized SQLite schema onto supported fields and declared paths."""

from collections import defaultdict, deque
import json

from healthbench.linking.linker import STOP, words


def terms(text):
    tokens = set(words(text)) - STOP
    return tokens | {w[:-1] for w in tokens if len(w) > 3 and w.endswith("s")}


def inspect(conn, names):
    """Keep composite keys intact, including implicit references to a primary key."""
    if conn.execute("SELECT 1 FROM sqlite_schema WHERE type='view'").fetchone():
        return None
    columns, primary, links = {}, {}, []
    for t in names:
        rows = conn.execute(
            "SELECT name,type,pk FROM pragma_table_xinfo(?) ORDER BY cid", (t,)
        ).fetchall()
        columns[t] = {c: dtype for c, dtype, _ in rows}
        primary[t] = [c for c, _, pk in sorted(rows, key=lambda r: r[2]) if pk]
    lookup = {t.lower(): t for t in names}
    for t in names:
        keys = defaultdict(list)
        for k, seq, parent, field, target in conn.execute(
            'SELECT id,seq,"table","from","to" FROM pragma_foreign_key_list(?) ORDER BY id,seq',
            (t,),
        ):
            other = lookup.get(parent.lower())
            if not other or (target is None and seq >= len(primary[other])):
                return None
            keys[k, other].append((field, target or primary[other][seq]))
        for (_, other), pairs in keys.items():
            if any(a not in columns[t] or b not in columns[other] for a, b in pairs):
                return None
            links.append((t, other, pairs))
    return columns, primary, links


def select(schema, question, evidence, entries):
    """Return None to retain the full DDL when the selection is underdetermined."""
    if not schema:
        return None
    columns, primary, links = schema
    query = terms(question)
    keep = defaultdict(set)
    for t, fields in columns.items():
        for c in fields:
            if f"{t}.{c}" in entries or query & terms(c):
                keep[t].add(c)
        if t in entries or query & terms(t):
            keep.setdefault(t, set())
    for item in (evidence or {}).get("candidate_database_values", []):
        keep[item["table"]].add(item["column"])
    if not keep:
        return None

    for t, fields in keep.items():
        if not fields:
            fields.update(columns[t])

    # Shortest paths through intervening tables, independent of FK direction.
    graph = defaultdict(set)
    for left, right, _ in links:
        graph[left].add(right)
        graph[right].add(left)
    start = min(keep)
    parents = {start: None}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        for neighbor in sorted(graph[node] - parents.keys()):
            parents[neighbor] = node
            queue.append(neighbor)
    if not keep.keys() <= parents.keys():
        return None
    for t in list(keep):
        while (t := parents[t]) is not None:
            keep[t].update(primary[t])
    edges = []
    for left, right, pairs in links:
        if left in keep and right in keep:
            edges.append((left, right, pairs))
            for a, b in pairs:
                keep[left].add(a)
                keep[right].add(b)
    projected = {}
    for t in sorted(keep):
        fields = keep[t] | set(primary[t]) if keep[t] else set(columns[t])
        projected[t] = dict(
            columns={c: v for c, v in columns[t].items() if c in fields},
            primary_key=primary[t],
        )
    if all(
        t in projected and projected[t]["columns"] == cols
        for t, cols in columns.items()
    ):
        return None
    return json.dumps(
        dict(selected_tables=projected, foreign_keys=edges), ensure_ascii=False
    )
