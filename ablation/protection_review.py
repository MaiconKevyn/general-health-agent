"""Validate each patch locally and record the gate before consulting any reference."""

from collections import Counter
from contextlib import closing
import json
import os
import sqlite3

import duckdb
from sqlglot import parse_one

from evaluation import sihrd9
from healthbench.adapters import QueryError
from healthbench.adapters.sqlite import SQLite
from healthbench.components import detection, investigation, protection

from . import protect as study, reconstruction_review as scoring
from .detection_review import ERRORS, checked, inspect, observe
from .investigate import normalize, require
from .journal import journal, fingerprint, response


def different(ctx, old_sql, new_sql, old, new):
    ordered = any(
        parse_one(sql, read=ctx["dialect"].lower()).args.get("order")
        for sql in (old_sql, new_sql)
    )
    return (
        old != new if ordered else Counter(map(tuple, old)) != Counter(map(tuple, new))
    )


def effects(case, duck, ctx, sql, rows, inputs, log):
    """No rows leave the process. Reuse the original probe if the scope matches."""
    current = ctx["current"]
    original = current["sql"]
    try:
        prior = scoring.run_candidate(case, original, duck)
    except ERRORS as exc:
        rejected = isinstance(
            exc,
            (
                QueryError,
                duckdb.BinderException,
                duckdb.ParserException,
                duckdb.CatalogException,
            ),
        ) or (
            getattr(exc, "sqlite_errorcode", None) == sqlite3.SQLITE_ERROR
            and "authorized" not in str(exc).lower()
        )
        if not rejected:
            return dict(state="baseline_unavailable")
        failed, changed = True, True
    else:
        failed = False
        changed = different(
            ctx, normalize(case, original), normalize(case, sql), prior, rows
        )
    if current["check"] in ("unavailable", "no_scope", "unsupported") and not failed:
        return dict(state="baseline_check_unavailable")
    req = detection.requirements(ctx["question"], ctx["declared"], ctx["requirements"])
    jobs = {}
    side = inspect(case, sql, ctx["dialect"].lower(), req, jobs)
    if side["probe"] in ("no_scope", "unsupported", "no_plan"):
        return dict(state="candidate_check_unavailable")
    after = {}
    source = "not_needed"
    if jobs:
        token = side["token"]
        data = inputs.aggregates.get(token)
        source = "phase_a"
        if data is None:
            data = log.get("aggregate", token)
            source = "phase_b"
        if data is None:
            db = duck if case.dataset == "sihrd9" else SQLite(case.db)
            data = log.freeze("aggregate", token, observe(db, jobs[token][1]))
            source = "new"
        if data["status"] != "ok":
            return dict(state="candidate_check_failed", source=source)
        after = detection.evidence(side["labels"], data["counts"])
    return dict(
        state="ok", changed=changed, execution_error=failed, after=after, source=source
    )


def authorize(ctx, answer, case, sql, obs):
    if obs["state"] != "ok":
        return obs["state"]
    try:
        return protection.gate(
            ctx,
            answer,
            normalize(case, ctx["current"]["sql"]),
            normalize(case, sql),
            dict.fromkeys(ctx["current"]["signals"], 1),
            obs["after"],
            obs["execution_error"],
            obs["changed"],
        )
    except ERRORS:
        return "validation_error"


def evaluate(log, inputs, key, ctx, answer, sql, duck, judge, verify):
    case = inputs.cases[key]
    token = f"{key}/{fingerprint(sql)}"
    obs = log.get("observation", token)
    result = log.get("score", token)
    if verify:
        require(obs is not None and result is not None, "Unconfirmed score")
    if result is None:
        try:
            rows = scoring.run_candidate(case, sql, duck)
        except ERRORS as exc:
            obs = log.freeze(
                "observation",
                token,
                dict(state="execution_error", reason=type(exc).__name__),
            )
        else:
            if obs is None:
                try:
                    reading = effects(case, duck, ctx, sql, rows, inputs, log)
                except ERRORS:
                    reading = dict(state="validation_error")
                obs = log.freeze("observation", token, reading)
            require(obs["state"] != "execution_error", "Inconsistent execution")
    require(obs is not None, "Missing evidence")
    verdict = authorize(ctx, answer, case, sql, obs)
    checked(log, "decision", token, verdict, verify)
    if result is None:
        # A reference failure stops the study. It cannot change an authorization.
        status = (
            "sql_error"
            if verdict == "execution_error"
            else scoring.assess(case, rows, judge)
        )
        result = log.freeze("score", token, dict(status=status))
    require(
        (result["status"] == "sql_error") == (verdict == "execution_error"),
        "Inconsistent gate",
    )
    return dict(verdict=verdict, status=result["status"], token=token)


def decisions(log, inputs, args, verify):
    judge = sihrd9.Judge(args.source)
    results = {}
    with closing(sihrd9.database(args.db, args.out)) as duck:
        for key, req in inputs.batch.items():
            call = log.get("call", key + "/" + fingerprint(req))
            answer = investigation.decode(response(call), req)
            ctx = json.loads(req["messages"][1]["content"])
            case = inputs.cases[key]
            state, sql = protection.candidate(
                ctx, answer, lambda sql, c=case: normalize(c, sql)
            )
            if sql:
                value = evaluate(
                    log, inputs, key, ctx, answer, sql, duck, judge, verify
                )
            else:
                value = dict(verdict=state, status=None, token=None)
            results[key] = dict(value, issue=answer["issue"] if answer else "invalid")
            if not verify and len(results) % 20 == 0:
                print(
                    len(results),
                    "proposals checked",
                    log.count("score"),
                    "candidate executions",
                    flush=True,
                )
    expected = {r["token"] for r in results.values() if r["token"]}
    require(
        all(
            dict(log.all(kind)).keys() == expected
            for kind in ("decision", "observation", "score")
        ),
        "Inconsistent logs",
    )
    return results


def main():
    args = study.arguments(["score", "verify"])
    verify = args.action == "verify"
    with journal(args.out) as log:
        inputs = study.prepare(args)
        require(
            log.get("audit", study.PROTECTED) == study.manifest(inputs),
            "Changed inputs",
        )
        generation = study.verify_calls(log, inputs.batch)
        require(generation == log.get("seal", "generation"), "Unsealed generation")
        outcomes = decisions(log, inputs, args, verify)
        seal = fingerprint(
            [
                generation,
                outcomes,
                list(log.all("aggregate")),
                list(log.all("observation")),
            ]
        )
        checked(log, "seal", "decisions", seal, verify)
        print(
            "sealed decisions",
            seal,
            Counter(o["verdict"] for o in outcomes.values()),
            flush=True,
        )
        from .protection_results import publish

        publish(inputs, outcomes, dict(log.all("call")), verify)


if __name__ == "__main__":
    os.umask(0o077)
    main()
