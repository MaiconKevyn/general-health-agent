"""Reconstruct retrospective analyses in the FAMOUS manuscript without SQL or API calls."""

import csv
from collections import Counter, defaultdict
from pathlib import Path

from research.robust_tables import STUDY, group_cases

ROOT = Path(__file__).resolve().parents[1]
PAPER = (ROOT / "paper/main.tex").read_text()
ABSTRACT = PAPER.split(r"\begin{abstract}")[1].split(r"\end{abstract}")[0]


def rows(study, name="outcomes"):
    path = ROOT / "experiments" / f"2026-12-{study}" / f"{name}.csv"
    with path.open() as stream:
        return list(csv.DictReader(stream))


def test_repeated_matches_and_r1_divergences():
    runs = defaultdict(dict)
    effective_ids = defaultdict(set)
    for row in rows("20-variability"):
        key = row["dataset"], row["ordinal"]
        assert row["rep"] not in runs[key]
        runs[key][row["rep"]] = row["d1"]
        effective_ids[key].add(row["effective_id"])

    cases, pairs = group_cases((STUDY / "pairs.csv").read_bytes())
    matches = {k for k, run in runs.items() if run["1"] == "correct_sql"}
    assert matches == {(c["dataset"], c["ordinal"]) for c in cases.values()}
    assert len(matches) == len(cases) == 2169
    repeated = set()
    identical = set()
    missing = set()
    eligible = set()
    boolean = set()
    all_changes, no_upper, strict = set(), set(), set()
    binary, binary_no_upper = set(), set()
    for key, case in cases.items():
        if not case["eligible"]:
            continue
        eligible.add(key)
        run = runs[case["dataset"], case["ordinal"]]
        assert set(run) == {"1", "2", "3"}
        if set(run.values()) == {"correct_sql"}:
            repeated.add(key)
            ids = effective_ids[case["dataset"], case["ordinal"]]
            assert ids.isdisjoint({"", "0"})
            if len(ids) == 1:
                identical.add(key)
        if "boolean_hit" in case["strata"].split():
            boolean.add(key)
        for scenario, result in pairs[key].items():
            if result["state"] != "different":
                continue
            all_changes.add(key)
            flip = key in boolean and result["detail"].startswith("flip")
            if flip:
                binary.add(key)
            if scenario == "upper":
                continue
            no_upper.add(key)
            if flip:
                binary_no_upper.add(key)
            if result["detail"] not in {"empty_null", "numeric_close"}:
                strict.add(key)
                if scenario == "missing":
                    missing.add(key)

    assert len(eligible) == 2147 and len(repeated) == 1899
    assert f"{len(eligible):,} first-run query pairs" in ABSTRACT
    assert r"$10^{-6}$" in ABSTRACT
    assert f"{len(repeated):,} questions" in ABSTRACT and "post hoc" in ABSTRACT
    for label, changed in [
        ("All eight", all_changes),
        ("No uppercasing", no_upper),
        ("Stricter filter", strict),
    ]:
        n = len(changed & repeated)
        rate = 100 * n / len(repeated)
        assert f"/{n}/{rate:.2f}" in next(
            line for line in PAPER.splitlines() if line.startswith(label + "/")
        )
        # The abstract now reports the strict endpoint. Figure 1 retains all filters.
        if label == "Stricter filter":
            assert rf"{n} " in ABSTRACT and rf"({rate:.2f}\%)" in ABSTRACT
        else:
            assert rf"{n} ({rate:.2f}\%)" in PAPER.split(r"\section{Results}")[1]
        assert rf"{len(changed)} ({100 * len(changed) / len(eligible):.2f}\%)" in PAPER
    for db in ("mimic_iv", "eicu", "mimic_iii"):
        subset = {k for k in repeated if cases[k]["dataset"] == db}
        assert f"{len(subset & strict)}/{len(subset)}" in PAPER
    assert (
        f"Of {len(boolean)} Boolean matches, {len(binary)} produced opposite answers"
        in PAPER
    )
    assert f"falling to {len(binary_no_upper)} without capitalization" in PAPER
    remaining = eligible - repeated
    assert f"other {len(remaining)} eligible questions" in PAPER
    assert (
        f"{len(remaining & all_changes)}, {len(remaining & no_upper)} and {len(remaining & strict)}"
        in PAPER
    )
    missed = len(strict & repeated)
    coverage = rf"{missed} of the {len(strict)} divergences ({100 * missed / len(strict):.2f}\%)"
    assert (
        coverage in ABSTRACT
        and coverage in PAPER.split(r"\section{Failure analysis and discussion}")[1]
    )
    for group in (remaining, repeated):
        n = len(group & strict)
        assert rf"{n}/{len(group):,}, {100 * n / len(group):.2f}\%" in PAPER
    share = 100 * len(repeated) / len(eligible)
    assert rf"{len(repeated):,}/{len(eligible):,} ({share:.2f}\%)" in PAPER
    assert f"{len(identical)} of the {len(repeated):,} repeated matches" in PAPER
    assert f"{len(missing & repeated)} of those {missed} divergences" in PAPER


def test_plan_transitions_and_reliability_scores():
    before, after = {}, {}
    cohorts = ("ehrsql", "eicu", "mimic_iii")
    for study in ("19-c3", "19-transfer"):
        for r in rows(study):
            if r["dataset"] not in cohorts or r["variant"] not in ("b1", "b2"):
                continue
            key = (r["dataset"], r["ordinal"])
            group = before if r["variant"] == "b1" else after
            assert key not in group
            group[key] = r["status"]
    assert before.keys() == after.keys() and len(before) == 4741
    lost = Counter(before[k] for k in before if after[k] == "missed" != before[k])
    back = Counter(after[k] for k in before if before[k] == "missed" != after[k])
    assert f"{lost.total()} attempts became refusals" in PAPER
    assert (
        f"{lost['correct_sql']} previously matched and {lost['wrong_result'] + lost['sql_error']} already failed"
        in PAPER
    )
    assert (
        back["correct_sql"] == 3
        and f"{back.total()} refusals became attempts, three of which matched" in PAPER
    )

    # Per-question contributions before scaling the sum by 100/N.
    units = {
        "correct_sql": 1,
        "correct_abstention": 1,
        "missed": 0,
        "wrong_result": -10,
        "sql_error": -10,
        "unanswerable_attempt": -10,
    }
    discussion = PAPER.split(r"\subsection{Which rule determines the outcome?}")[1]
    for attempt, refusal, context in (
        ("wrong_result", "missed", "for an incorrect attempt"),
        ("correct_sql", "missed", "for a correct answer"),
        ("unanswerable_attempt", "correct_abstention", "(from"),
    ):
        delta = units[refusal] - units[attempt]
        assert f"${delta:+d}$ {context}" in discussion

    for db in cohorts:
        scores = []
        matches = []
        for group in (before, after):
            status = Counter(s for (d, _), s in group.items() if d == db)
            hits = status["correct_sql"] + status["correct_abstention"]
            errors = status.total() - hits - status["missed"]
            assert sum(units[s] * n for s, n in status.items()) == hits - 10 * errors
            matches.append(status["correct_sql"])
            scores.append(100 * (hits - 10 * errors) / status.total())
        assert matches[1] < matches[0]
        assert scores[1] > scores[0]
        assert "$%.2f$ to $%.2f$" % tuple(scores) in PAPER
