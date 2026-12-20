"""Use pinned Spider/EHRSQL scoring primitives, with read-only execution."""

import sys
import sqlite3
from functools import lru_cache

from .database import execute
from .prepare import RAW, check_repos


@lru_cache
def scorers():
    check_repos()
    sys.path[:0] = [str(RAW / "suite"), str(RAW / "ehrsql/scoring_program")]
    try:
        import exec_eval
        import scoring_utils
        import postprocessing

        return exec_eval, scoring_utils, postprocessing
    finally:
        del sys.path[:2]


def query(c, sql, path=None):
    spider, _, ehr = scorers()
    if c.dataset == "ehrsql":
        sql = ehr.post_process_sql(sql)
    if c.dataset == "spider":
        sql = spider.replace_cur_year(spider.postprocess(sql))
    return execute(path or c.db, sql)


def equal(c, gold, pred):
    spider, utils, _ = scorers()
    if c.dataset == "ehrsql":
        return utils.process_answer(gold) == utils.process_answer(pred)
    if c.dataset == "bird":
        return set(gold) == set(pred)
    return spider.result_eq(gold, pred, order_matters="order by" in c.gold.lower())


def audit_case(c):
    result = {"key": c.key, "db": c.db.stem, "answerable": c.gold is not None}
    try:
        rows = query(c, c.gold) if c.gold is not None else None
        result["rows"] = len(rows) if rows is not None else None
        if c.dataset == "ehrsql":
            utils = scorers()[1]
            answer = utils.process_answer(rows) if rows is not None else "null"
            if answer != utils.process_answer(c.answer):
                result["mismatch"] = True
    except (sqlite3.Error, ValueError) as e:
        result["error"] = str(e)
    return result
