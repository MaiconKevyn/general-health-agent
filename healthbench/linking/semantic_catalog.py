"""Persistent, question-independent field evidence for immutable data snapshots."""

from hashlib import sha256
import json
import os
from tempfile import NamedTemporaryFile

from .documentation import Dictionary, clean
from .induction import columns

VERSION = "h10-v1"


def fingerprint(value):
    return sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def definition(doc, table, column):
    meta = doc.get("tables", {}).get(table, {})
    text = (
        meta.get("columns", {}).get(column)
        if column is not None
        else meta.get("description")
    )
    return clean(
        text.get("desc", text.get("description")) if isinstance(text, dict) else text
    )


def observe(sample, column):
    if not sample or column not in sample[2]:
        return None
    size, complete, fields = sample
    distinct, nulls = fields[column][:2]
    if not size or distinct == 0:
        return None
    # Fractions are rounded. Only assert repetition if even the lower bound exceeds distinct.
    tags = []
    if distinct == size:
        tags.append("all distinct")
    elif distinct < size * (1 - nulls - 0.001):
        tags.append("repeats")
    if nulls > 0:
        tags.append("has nulls")
    if tags:
        return ("snapshot" if complete else "prefix") + ", " + ", ".join(tags)


def build(conn, names, profile, documented, inferred):
    facts = {}
    for table in names:
        types = dict(
            conn.execute(
                "SELECT name,type FROM pragma_table_info(?)", [table]
            ).fetchall()
        )
        for col in [None, *names[table]]:
            key = table if col is None else f"{table}.{col}"
            if key in facts:
                raise ValueError("Ambiguous field identifier")
            item = {"declared": types[col] or "column" if col is not None else "table"}
            for source, doc in (("documented", documented), ("inferred", inferred)):
                text = definition(doc, table, col)
                if text:
                    item[source] = text
            observed = observe(profile["tables"].get(table), col)
            if observed:
                item["observed"] = observed
            facts[key] = item
    return facts


def materialize(folder, conn, names, *, snapshot, model, documented, produce, revision):
    """The caller supplies an immutable snapshot and a version of the induction recipe."""
    if columns(conn, names) != names:
        raise ValueError("Schema mismatch")
    sources = dict(
        version=VERSION,
        declared=snapshot,
        scope=fingerprint(names),
        documented=fingerprint(documented),
        observed="E.1",
        inferred=model,
        revision=revision,
    )
    key = fingerprint(sources)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / (key + ".json")
    if not path.exists():
        profile, inferred = produce()
        facts = build(conn, names, profile, documented, inferred)
        payload = dict(
            sources=sources, facts=facts, digest=fingerprint([sources, facts])
        )
        with NamedTemporaryFile(mode="w", dir=folder, delete=False) as tmp:
            json.dump(payload, tmp, ensure_ascii=False)
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            pass
        finally:
            os.unlink(tmp.name)
    payload = json.loads(path.read_text())
    if payload["sources"] != sources or payload["digest"] != fingerprint(
        [sources, payload["facts"]]
    ):
        raise ValueError("Catalog drift")
    return key, payload


class Catalog:
    """Rank by the most authoritative available meaning. Confirmations never touch disk."""

    def __init__(self, conn, names, payload, confirmed=None):
        self.facts = {}
        tables = {}
        for table, cols in names.items():
            entry = tables[table] = {"columns": {}}
            for col in [None, *cols]:
                key = table if col is None else f"{table}.{col}"
                fact = payload["facts"][key]
                meaning = {"confirmed": clean((confirmed or {}).get(key)), **fact}
                source = next(
                    (
                        k
                        for k in ("confirmed", "documented", "inferred")
                        if meaning.get(k)
                    ),
                    None,
                )
                if not source:
                    continue
                self.facts[key] = {
                    k: v for k, v in fact.items() if k in ("declared", "observed")
                }
                self.facts[key][source] = meaning[source]
                if col is None:
                    entry["description"] = meaning[source]
                else:
                    entry["columns"][col] = meaning[source]
        self.index = Dictionary(conn, names, {"tables": tables}) if self.facts else None

    def lookup(self, question):
        return (
            {k: self.facts[k].copy() for k in self.index.lookup(question)}
            if self.index
            else {}
        )
