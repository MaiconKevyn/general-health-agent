from datetime import date, datetime
from decimal import Decimal

import pytest

from healthbench_lab.vote import (
    ERROR,
    REFUSED,
    Candidate,
    candidate,
    choose,
    signature,
)


def test_signature_ignores_row_order_and_numeric_type():
    assert signature([(1, "a"), (2.0, None)]) == signature(
        [(Decimal(2), None), (True, "a")]
    )
    assert signature([(0.1 + 0.2,)]) == signature([(0.3,)])
    assert signature([(0.0,)]) == signature([(-0.0,)])


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ([(1,)], [(1,), (1,)]),
        ([(1, 2)], [(2, 1)]),
        ([(None,)], []),
        ([("1",)], [(1,)]),
        ([("A",)], [("a",)]),
    ],
)
def test_signature_keeps_meaningful_differences(a, b):
    assert signature(a) != signature(b)


def test_dates_match_the_text_sqlite_returns():
    assert signature([(date(2020, 1, 2),)]) == signature([("2020-01-02",)])
    assert signature([(datetime(2020, 1, 2, 3),)]) == signature(
        [("2020-01-02 03:00:00",)]
    )


def options(*results):
    return [Candidate(str(i), f"q{i}", r) for i, r in enumerate(results)]


@pytest.mark.parametrize(
    ("results", "winner", "votes"),
    [
        (("x", "y", "y"), "1", 2),
        (("x", "y", "z"), "0", 1),
        (("x", "y", "y", "x"), "0", 2),
        ((ERROR, "y", "z"), "1", 1),
        ((ERROR, ERROR, "y"), "2", 1),
        ((ERROR, ERROR), "0", 0),
        (("x", REFUSED, REFUSED), "1", 2),
        (("x", REFUSED), "0", 1),
    ],
)
def test_choice(results, winner, votes):
    picked, count = choose(options(*results))
    assert (picked.name, count) == (winner, votes)


def test_candidate_never_votes_after_a_failure():
    def broken(sql):
        raise RuntimeError(sql)

    assert candidate("a", "q", broken).result == ERROR
    assert candidate("a", None, broken).result == REFUSED
    assert candidate("a", None, broken, invalid=True).result == ERROR
    with pytest.raises(ValueError):
        choose([])


def test_paired_statistics():
    from research.vote_rule import blocks, mean_effect, sign_test

    assert sign_test(0, 0) == 1 and sign_test(5, 0) == 0.0625
    rows = {0: (True, False), 1: (True, True), 2: (False, True)}
    assert blocks(rows, {0: "a", 1: "a", 2: "b"}) == [(1, 2), (-1, 1)]
    point, low, high = mean_effect([[(1, 1)] * 4, [(0, 1)] * 4], draws=50)
    assert (point, low, high) == (50, 50, 50)


def test_no_priority_uses_external_documentation():
    from research.vote_rule import PRIORITY

    for name in ("sihrd9", "spider", "bird"):
        assert set(PRIORITY[name]) == {"h10_nodoc", "d1", "h8"}
