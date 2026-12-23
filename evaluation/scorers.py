"""Score one query with the published rules of its dataset."""

import ast
from functools import lru_cache
import re
import sqlite3
import sys
from time import monotonic

from healthbench.adapters import QueryError
from healthbench.adapters.sqlite import execute
from . import sihrd9
from .cm import component_match
from .datasets import DRIVE, EHR22, EHR22_FILES, RAW, check_repos, digest

CORRECT = sihrd9.ACCEPTED | {"correct_sql", "correct_abstention"}
FAILURES = (ValueError, OverflowError, sqlite3.Error)


@lru_cache
def upstream():
    """Pinned Spider and EHRSQL 2024 primitives."""
    check_repos()
    sys.path[:0] = [str(RAW / "suite"), str(RAW / "ehrsql/scoring_program")]
    try:
        import exec_eval
        import postprocessing
        import scoring_utils

        return exec_eval, scoring_utils, postprocessing
    finally:
        del sys.path[:2]


@lru_cache
def ehrsql22():
    """Pure functions of the original EHRSQL scorer, without its executor."""
    path = EHR22 / "evaluate.py"
    if digest(path) != EHR22_FILES["evaluate.py"]:
        raise ValueError("Scorer changed")
    names = ("post_process_sql", "process_answer")
    body = [
        n
        for n in ast.parse(path.read_text()).body
        if isinstance(n, ast.FunctionDef) and n.name in names
    ]
    scope = {"re": re}
    exec(compile(ast.Module(body=body, type_ignores=[]), str(path), "exec"), scope)
    return [scope[n] for n in names]


def query(case, sql):
    if case.dataset in DRIVE:
        return execute(
            case.db, ehrsql22()[0](sql, current_time=case.reference_time), 60
        )
    spider, _, ehr = upstream()
    if case.dataset == "ehrsql":
        sql = ehr.post_process_sql(sql)
    elif case.dataset == "spider":
        sql = spider.replace_cur_year(spider.postprocess(sql))
    return execute(case.db, sql)


def equal(case, gold, rows):
    if case.dataset in DRIVE:
        process = ehrsql22()[1]
        return process(gold) == process(rows)
    if case.dataset == "bird":
        return set(gold) == set(rows)
    spider, utils, _ = upstream()
    if case.dataset == "ehrsql":
        return utils.process_answer(gold) == utils.process_answer(rows)
    return spider.result_eq(gold, rows, order_matters="order by" in case.gold.lower())


class Scorer:
    """`database` and `source` are needed only for SIHRD9."""

    def __init__(self, database=None, source=None):
        self.database = database
        self.judge = sihrd9.Judge(source) if source else None
        self.references = {}

    def status(self, case, sql, invalid=False):
        if invalid:
            return "invalid"
        if not sql:
            return "missed" if case.gold is not None else "correct_abstention"
        if case.dataset == "sihrd9":
            return self.duck(case, sql)
        try:
            rows = query(case, sql)
        except FAILURES:
            return "sql_error"
        if case.gold is None:
            return "unanswerable_attempt"
        # A broken reference must stop the evaluation, never count against the agent.
        if case.key not in self.references:
            self.references[case.key] = query(case, case.gold)
        same = equal(case, self.references[case.key], rows)
        return "correct_sql" if same else "wrong_result"

    def duck(self, case, sql):
        import duckdb

        try:
            return self.judge(case.id, self.database.execute(sql))
        except (
            QueryError,
            ValueError,
            ArithmeticError,
            TimeoutError,
            RuntimeError,
            duckdb.Error,
        ):
            return "sql_error"

    def __call__(self, case, sql, invalid=False):
        start = monotonic()
        status = self.status(case, sql, invalid)
        return dict(
            answerable=case.gold is not None,
            status=status,
            correct=status in CORRECT,
            refused=not sql and not invalid,
            cm=component_match(case.gold, sql),
            elapsed_s=monotonic() - start,
        )
