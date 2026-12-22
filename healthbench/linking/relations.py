"""Question-independent relation discovery for bounded, immutable snapshots."""

from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
import json
import os
import re
import sqlite3
from tempfile import NamedTemporaryFile
import threading
import time

from .induction import columns
from .profiler import quote
from .semantic_catalog import fingerprint
from .semantics import foreign_keys

VERSION = "h14-v1"
LIMIT = 2048
MIN_SUPPORT = 10
MAX_FIELDS = 128
MAX_TABLES = 128
LABEL = re.compile(
    r"(?:^|_)(?:name|label|title|description|desc|nome|descricao|rotulo)(?:_|$)", re.I
)
MAX_COLUMNS = 512


def sample(db, table, cols):
    # Read only short, bounded values. No row or literal is persisted.
    parts = []
    for c in cols:
        v = f"CAST({quote(c)} AS VARCHAR)"
        parts.append(f"CASE WHEN length({v}) <= 96 THEN {v} END")
    sql = f"SELECT {','.join(parts)} FROM main.{quote(table)} LIMIT {LIMIT + 1}"
    timer = None
    if isinstance(db, sqlite3.Connection):
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8_000_000)
        deadline = time.monotonic() + 5
        db.set_progress_handler(lambda: time.monotonic() > deadline, 5000)
    else:
        timer = threading.Timer(5, db.interrupt)
        timer.start()
    try:
        rows = db.execute(sql).fetchall()
    finally:
        if timer:
            timer.cancel()
            timer.join()
        else:
            db.set_progress_handler(None, 0)
    return rows[:LIMIT], len(rows) > LIMIT


def timestamps(values):
    result = []
    for v in values:
        if v is None:
            result.append(None)
        else:
            if not re.match(r"^\d{4}-\d\d-\d\d(?:$|[ T])", v):
                return None
            try:
                dt = datetime.fromisoformat(v)
            except ValueError:
                return None
            if dt.tzinfo is not None:
                return None
            result.append(dt)
    return result


def order(a, b):
    pairs = [
        (x, y) for x, y in zip(a, b, strict=True) if x is not None and y is not None
    ]
    if len(pairs) < MIN_SUPPORT:
        return None
    earlier = sum(x < y for x, y in pairs)
    later = sum(x > y for x, y in pairs)
    if min(earlier, later) or max(earlier, later) < MIN_SUPPORT:
        return None
    return (earlier > later, len(pairs))


def dependency(a, b):
    # A unique identifier would satisfy any dependency vacuously.
    mapping = {}
    repeated = set()
    for x, y in zip(a, b, strict=True):
        if x is None or y is None:
            continue
        if x in mapping:
            if mapping[x] != y:
                return 0
            repeated.add(x)
        mapping[x] = y
    if len(repeated) < MIN_SUPPORT or len({mapping[k] for k in repeated}) < 2:
        return 0
    return len(repeated)


def discover(db, names):
    if columns(db, names) != names:
        raise ValueError("Schema drift")
    declared = {tuple(pair) for pair in foreign_keys(db, names)}
    result = []
    profiles = {}

    def add(kind, left, right, n, prefix):
        result.append(
            dict(
                kind=kind,
                left=left,
                right=right,
                scope="prefix" if prefix else "snapshot",
                support="100+" if n >= 100 else "10-99",
            )
        )

    remaining = MAX_COLUMNS
    for table in sorted(names)[:MAX_TABLES]:
        cols = [c for c in names[table] if "." not in c][: min(MAX_FIELDS, remaining)]
        if "." in table or not cols:
            continue
        remaining -= len(cols)
        rows, prefix = sample(db, table, cols)
        if len(rows) < MIN_SUPPORT:
            continue
        data = {}
        dates = {}
        for c, values in zip(cols, zip(*rows, strict=True), strict=True):
            name = f"{table}.{c}"
            freq = Counter(v for v in values if v is not None)
            if len(freq) < 2 or freq.total() < MIN_SUPPORT:
                continue
            data[name] = values
            profiles[name] = (freq, prefix)
            parsed = timestamps(values)
            if parsed:
                dates[name] = parsed
        for a, b in combinations(dates, 2):
            event = order(dates[a], dates[b])
            if event:
                forward, n = event
                add("not_after", a if forward else b, b if forward else a, n, prefix)
        for a, values in data.items():
            freq = profiles[a][0]
            repeats = sum(n > 1 for n in freq.values())
            if repeats < MIN_SUPPORT:
                continue
            for b, other in data.items():
                if a == b:
                    continue
                n = dependency(values, other)
                if n:
                    add("determines", a, b, n, prefix)
    # Check candidate dimensions only, never persist their vocabularies.
    by_table = defaultdict(list)
    for k in profiles:
        by_table[k.split(".")[0]].append(k)
    for a, (source, prefix) in profiles.items():
        source_name = a.split(".")[1].casefold()
        if len(source) < MIN_SUPPORT:
            continue
        for b, (target, partial) in profiles.items():
            table, column = b.split(".")
            if table == a.split(".")[0] or partial or len(target) != target.total():
                continue
            fk = (a, b) in declared
            if not fk and (
                column.casefold() != source_name or source_name in {"id", "key"}
            ):
                continue
            hits = len(source.keys() & target.keys())
            if hits < MIN_SUPPORT or hits / len(source) < 0.95:
                continue
            add("declared_lookup" if fk else "possible_lookup", a, b, hits, prefix)
            for field in by_table[table]:
                if field != b and LABEL.search(field.split(".")[1]):
                    add("possible_label", b, field, hits, prefix)
    unique = {(e["kind"], e["left"], e["right"]): e for e in result}
    grain = {
        k: dict(
            pattern="repeated" if len(freq) < freq.total() else "distinct",
            scope="prefix" if prefix else "snapshot",
        )
        for k, (freq, prefix) in profiles.items()
    }
    return dict(
        edges=[unique[k] for k in sorted(unique)],
        grain=grain,
        inspected=MAX_COLUMNS - remaining,
    )


def materialize(folder, db, names, snapshot):
    if columns(db, names) != names:
        raise ValueError("Schema drift")
    source = dict(
        version=VERSION, snapshot=snapshot, scope=fingerprint(names), limit=LIMIT
    )
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / (fingerprint(source) + ".json")
    if not path.exists():
        graph = discover(db, names)
        payload = dict(source=source, graph=graph, digest=fingerprint([source, graph]))
        with NamedTemporaryFile(mode="w", dir=folder, delete=False) as tmp:
            json.dump(payload, tmp, ensure_ascii=False)
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            pass
        finally:
            os.unlink(tmp.name)
    payload = json.loads(path.read_text())
    if payload["source"] != source or payload["digest"] != fingerprint(
        [source, payload["graph"]]
    ):
        raise ValueError("Relation cache drift")
    return payload["graph"]


def relevant(graph, choices):
    """Prefer direct relationships, then one-hop context and possible code labels."""
    nodes = {c[k] for c in choices for k in ("current", "alternative")}

    def priority(e):
        degree = sum(e[k] in nodes for k in ("left", "right"))
        return (
            -degree,
            e["kind"] != "not_after",
            e["kind"] == "determines",
            e["left"],
            e["right"],
        )

    touching = [e for e in graph["edges"] if e["left"] in nodes or e["right"] in nodes]
    selected = sorted(touching, key=priority)[:8]
    keys = {e["right"] for e in selected if e["kind"].endswith("lookup")}
    labels = [
        e
        for e in graph["edges"]
        if e["kind"] == "possible_label" and e["left"] in keys and e not in selected
    ]
    return dict(
        edges=selected + labels[:2],
        grain={k: graph["grain"][k] for k in sorted(nodes & graph["grain"].keys())},
    )
