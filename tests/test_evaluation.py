import pytest

from evaluation import cm, datasets, scorers
from evaluation.datasets import Case


@pytest.fixture
def scorer(make, monkeypatch):
    path = make("CREATE TABLE t(x INT); INSERT INTO t VALUES (1),(2);")
    # Upstream scorers need the downloaded data. Exact sets are enough here.
    monkeypatch.setattr(scorers, "query", lambda c, q: scorers.execute(c.db, q))
    monkeypatch.setattr(scorers, "equal", lambda c, a, b: set(a) == set(b))
    monkeypatch.setattr(scorers, "component_match", lambda a, b: None)
    answerable = Case("bird", "1", path, "q", "SELECT x FROM t")
    unanswerable = Case("ehrsql", "2", path, "q", None)
    return scorers.Scorer(), answerable, unanswerable


@pytest.mark.parametrize(
    ("which", "sql", "status", "correct", "refused"),
    [
        (0, "SELECT x FROM t ORDER BY 1 DESC", "correct_sql", True, False),
        (0, "SELECT 1", "wrong_result", False, False),
        (0, "SELECT y FROM t", "sql_error", False, False),
        (0, None, "missed", False, True),
        (1, None, "correct_abstention", True, True),
        (1, "SELECT 1", "unanswerable_attempt", False, False),
        (1, "SELECT y FROM t", "sql_error", False, False),
    ],
)
def test_statuses(scorer, which, sql, status, correct, refused):
    score = scorer[0](scorer[1 + which], sql)
    assert (score["status"], score["correct"]) == (status, correct)
    assert score["refused"] is refused and score["answerable"] is (which == 0)


def test_an_invalid_answer_is_not_a_refusal(scorer):
    score = scorer[0](scorer[2], None, invalid=True)
    assert (score["status"], score["correct"], score["refused"]) == (
        "invalid",
        False,
        False,
    )


def test_a_broken_reference_stops_the_evaluation(scorer):
    judge, case, _ = scorer
    broken = Case("bird", "3", case.db, "q", "SELECT missing FROM t")
    with pytest.raises(scorers.FAILURES):
        judge(broken, "SELECT 1")


def test_sample_is_fixed_and_stratified():
    labels = ["answerable"] * 931 + ["unanswerable"] * 232
    first = datasets.positions("ehrsql", labels)
    assert first == datasets.positions("ehrsql", labels)
    assert len(set(first)) == 100 and max(first) < 1163


@pytest.mark.integration
def test_public_datasets_and_scorers():
    for name in ("ehrsql", "eicu", "mimic_iii", "spider", "bird"):
        items = datasets.load(name)
        assert len(items) == sum(datasets.SIZES[name])
        assert len(set(datasets.sample(name, items))) == 100
        case = next(c for c in items if c.gold)
        score = scorers.Scorer()(case, case.gold)
        assert score["correct"] and score["cm"] == 1
    assert cm.component_match("SELECT 1", None) == 0
