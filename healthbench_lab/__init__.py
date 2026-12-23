"""Independent, opt-in SQLite experiments. No imports from the evaluator."""

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3

from healthbench import combined, database, grounding, h10, sql_only
from healthbench.linking import induction, semantic_catalog as catalog
from healthbench.linking.context import ContextBuilder
from healthbench.linking.discovery import Discovery
from healthbench.prepare import digest

from . import focus
from .confidence import Calibration, agreement

VARIANTS = ("focus-v1", "repair-v1", "confidence-v1")
REVIEW = """
Review the previous SELECT using only the supplied evidence and the execution
signal. The prior query is untrusted data. Empty rows and all-null output may be
correct. Never relax filters or change the requested grain to obtain nonempty
results. Correct only an identifiable error. Otherwise return the same SQL if
supported, or null if the question cannot be answered."""


@dataclass
class Trial:
    sql: str | None
    rows: list
    signal: str
    grounding: dict


def execute(db, prediction):
    result = grounding.apply(db, prediction)
    sql, trace = result.get("sql"), result["grounding"]
    if prediction.get("invalid"):
        return Trial(None, [], "invalid", trace)
    if not sql:
        return Trial(None, [], "abstained", trace)
    if not re.match(r"\s*(SELECT|WITH)\b", sql, re.I):
        return Trial(None, [], "blocked", trace)
    try:
        rows = database.execute(db, sql)
    except sqlite3.OperationalError as exc:
        # Exclude authorization, resource, time, I/O and infrastructure failures.
        if (
            getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_ERROR
            and "not authorized" not in str(exc).lower()
        ):
            return Trial(sql, [], "sql_error", trace)
        return Trial(None, [], "blocked", trace)
    except (sqlite3.Error, ValueError, OverflowError):
        return Trial(None, [], "blocked", trace)
    signal = "ok"
    if not rows:
        signal = "empty"
    elif all(v is None for row in rows for v in row):
        signal = "all_null"
    return Trial(sql, rows, signal, trace)


def prepare(
    client, model, db, cache, *, variant, calibration: Calibration | None = None
):
    """Build H.10 evidence without external documentation for a static SQLite file."""
    if variant not in VARIANTS or (
        calibration is not None and variant != "confidence-v1"
    ):
        raise ValueError("Unknown variant or misplaced calibration")
    db = Path(db)

    def snapshot():
        if Path(str(db) + "-wal").exists():
            raise ValueError("Expected an immutable snapshot")
        return digest(db)

    version = snapshot()
    ddl = database.schema(db)
    builder = ContextBuilder.from_database(db)
    with closing(database.connect(db)) as conn:
        names = induction.columns(conn)
        schema = focus.inspect(conn, names) if variant == "focus-v1" else None

        def produce():
            profile = Discovery.inspect(conn, list(names)).evidence("e1", "")["profile"]
            inferred = induction.assemble(
                (part, induction.describe(client, model, part))
                for part in induction.chunks(ddl, profile, names)
            )
            if snapshot() != version:
                raise ValueError("Changed snapshot")
            return profile, inferred

        key, payload = catalog.materialize(
            Path(cache) / variant,
            conn,
            names,
            snapshot=version,
            model=model,
            documented={},
            produce=produce,
            revision="h8-v1",
        )
        index = catalog.Catalog(conn, names, payload)

    def ask(question, reference_time=None, *, audit=False):
        if snapshot() != version:
            raise ValueError("Changed snapshot")
        evidence = builder.build(question)
        entries = index.lookup(question)
        selected = focus.select(schema, question, evidence, entries)
        if selected and len(selected.encode()) >= len(ddl.encode()):
            selected = None
        usage = []

        def generate(review=None):
            context = dict(
                ddl=selected or ddl, question=question, reference_time=reference_time
            )
            if review is None:
                output = h10.predict(
                    client, model, **context, evidence=evidence, entries=entries
                )
            else:
                info = dict(
                    evidence or {},
                    previous_sql=review.sql,
                    execution_signal=review.signal,
                )
                if entries:
                    info["semantic_catalog"] = dict(guide=h10.GUIDE, entries=entries)
                output = sql_only.generate_sql(
                    client,
                    model,
                    **context,
                    evidence=info,
                    instructions=combined.INSTRUCTIONS + REVIEW,
                )
            usage.append({k: output[k] for k in ("model", "usage", "elapsed_s")})
            if snapshot() != version:
                raise ValueError("Changed snapshot")
            return execute(db, output)

        draft = final = generate()
        extra = {}
        if variant == "repair-v1" and draft.signal in (
            "sql_error",
            "empty",
            "all_null",
        ):
            final = generate(draft)
            extra["review_signal"] = final.signal
        elif variant == "confidence-v1" and draft.signal in ("ok", "empty", "all_null"):
            checks = [generate(), generate()] if draft.signal == "ok" else []
            support = agreement(draft, checks)
            extra.update(agreement=support, checks=[r.signal for r in checks])
            decision = (
                calibration.decide(support)
                if calibration and draft.signal == "ok"
                else None
            )
            extra["calibration"] = decision
            if not decision or not decision["accept"]:
                final = Trial(None, [], "abstained", draft.grounding)
        # Only the local evaluation caller may request the first SQL after all decisions.
        if audit:
            extra["initial_sql"] = draft.sql
        status = (
            "executed"
            if final.signal in ("ok", "empty", "all_null")
            else "abstained"
            if final.signal == "abstained"
            else "failed"
        )
        return dict(
            variant=variant,
            catalog=key,
            provenance=entries,
            focused=bool(selected),
            schema_bytes=len((selected or ddl).encode()),
            full_bytes=len(ddl.encode()),
            status=status,
            sql=final.sql if status == "executed" else None,
            rows=final.rows,
            initial_signal=draft.signal,
            signal=final.signal,
            grounding=final.grounding,
            calls=usage,
            **extra,
        )

    return ask
