"""H.2 selects the temporal or original planner before the only model call."""

from functools import lru_cache
import re

import sqlglot
from sqlglot import exp

from . import inference, temporal
from .linking.linker import words

# A calendar year, relative window, date, trend, event order or interval.
_CUE = re.compile(
    r"\b(?:[12]\d{3}|years?|months?|weeks?|days?|hours?|minutes?|quarters?|"
    r"january|february|march|april|june|july|august|september|october|november|december|"
    r"(?:in|during) may|janeiro|fevereiro|marco|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro|"
    r"annual\w*|yearly|monthly|weekly|daily|hourly|quarterly|dates?|when|"
    r"today|yesterday|tomorrow|before|after|since|until|during|latest|earliest|"
    r"most recent|first time|last time|how long|duration|trend\w*|periods?|"
    r"anos?|mes(?:es)?|semanas?|dias?|horas?|minutos?|trimestres?|semestres?|"
    r"anua\w*|mensal\w*|mensais|semanal\w*|diari\w*|datas?|quando|hoje|ontem|"
    r"amanha|antes|depois|desde|durante|mais recente|quanto tempo|duracao|"
    r"tendencia\w*|evolucao|periodos?|sazonal\w*|competencia)\b"
)
_AGE = re.compile(
    r"\b(?:\d+ (?:years? old|years? of age|anos de idade)|"
    r"(?:idade|menor(?:es)? de|maior(?:es)? de|ate|acima de|abaixo de|de) "
    r"\d{1,3}(?: a \d{1,3})? anos?)\b"
)
_DATE_NAME = re.compile(
    r"(?:^| )(?:date|time|timestamp|data|dt|datetime)(?: |$)|"
    r" (?:at|on)$"
)
_ISO = re.compile(r"^9999_99_99(?:$|_)")


def temporal_question(question):
    text = " ".join(words(question))
    return bool(_CUE.search(_AGE.sub(" ", text)))


@lru_cache(maxsize=64)
def columns(ddl, dialect):
    """Inspect physical table definitions, never execute supplied DDL."""
    try:
        trees = sqlglot.parse(ddl, read=dialect.lower())
    except (sqlglot.errors.SqlglotError, RecursionError):
        return ()
    tables = []
    for tree in trees:
        if not (
            isinstance(tree, exp.Create)
            and tree.kind == "TABLE"
            and isinstance(tree.this, exp.Schema)
        ):
            continue
        fields = []
        for col in tree.this.expressions:
            if isinstance(col, exp.ColumnDef):
                kind = col.args.get("kind")
                typed = bool(
                    kind
                    and kind.is_type(
                        "date", "datetime", "timestamp", "timestamptz", "time"
                    )
                )
                fields.append((col.name, typed))
        tables.append((tree.this.this.name, tuple(fields)))
    return tuple(tables)


def route(ddl, question, evidence, dialect="SQLite"):
    """Look for competing temporal roles within one plausible relation."""
    if not temporal_question(question):
        return "no_time"
    profile = (evidence or {}).get("profile", {}).get("tables", {})
    definitions = (evidence or {}).get("documentation", {}).get("definitions", {})
    tables = columns(ddl, dialect)
    if not tables:
        return "no_schema"
    query = {w[:5] for w in words(question) if len(w) >= 4}
    candidates = []
    for table, fields in tables:
        entries = profile.get(table, [0, False, {}])[2]
        dates = set()
        for field, typed in fields:
            stats = entries.get(field, [])
            shape = stats[3] if len(stats) > 3 else ""
            label = " ".join(words(re.sub(r"([a-z])([A-Z])", r"\1 \2", field)))
            desc = definitions.get(f"{table}.{field}", "")
            if (
                typed
                or _ISO.match(shape)
                or _DATE_NAME.search(label)
                or re.search(r"\b(date|timestamp|data)\b", desc, re.I)
            ):
                dates.add(field.casefold())
        candidates.append((any(w[:5] in query for w in words(table)), len(dates)))
    # A mentioned relation takes priority over an unrelated multi-date table.
    if any(named for named, _ in candidates):
        candidates = [c for c in candidates if c[0]]
    return "competing" if any(n >= 2 for _, n in candidates) else "no_competition"


def predict(
    client, model, ddl, question, evidence, *, dialect="SQLite", reference_time=None
):
    decision = route(ddl, question, evidence, dialect)
    args = (client, model, ddl, question, evidence)
    options = dict(dialect=dialect, reference_time=reference_time)
    if decision == "competing":
        record = temporal.predict(*args, **options)
    else:
        record = inference.predict(*args, variant="f3", **options)
    return dict(record, route=decision)
