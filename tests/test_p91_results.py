"""Cross-check P9.1 against the public rows and the disjoint membership masks."""

from decimal import Decimal
from statistics import mean

import pytest

from ablation import report


def test_p91_population_and_diagnostics():
    runs = {r.name: r for r in report.load()}
    full, triage = runs["full"], runs["triage"]
    summary = report.read(report.RESULTS / "p91/metrics.csv")
    assert len(summary) == 48 * 3
    assert set(d for d, c in full.cells if c == "vote") == set(report.VOTE_REQUIRED)
    assert sum(len(rows) for rows in full.cells.values()) == 50593 + 3220 + 2 * 6675
    assert sum(len(rows) for rows in triage.cells.values()) == 1800
    for row in summary:
        d, arm = row["dataset"], row["arm"]
        selected = triage.cells[d, "h10_nodoc"].keys()
        assert len(selected) == 100
        assert all(
            triage.cells[d, a].keys() == selected for a in ("repair", "cpt_noval")
        )
        split = row["split"]
        items = [
            r
            for q, r in full.cells[d, arm].items()
            if split == "full" or (q in selected) == (split == "development")
        ]
        ans = [r for r in items if r["answerable"] == "1"]
        other = [r for r in items if r["answerable"] == "0"]
        assert len(items) == int(row["n"])
        assert len(ans) == int(row["answerable"])
        assert sum(int(r["correct"]) for r in ans) == int(row["correct"])
        assert sum(int(r["refused"]) for r in ans) == int(row["missed"])
        assert sum(int(r["correct"]) for r in other) == int(row["refused"])
        assert len(other) - int(row["refused"]) == int(row["attempted_unanswerable"])
        assert int(row["errors"]) + int(row["errors_unanswerable"]) == sum(
            r["status"]
            not in {
                "correct_sql",
                "exato",
                "superset",
                "series",
                "correct_abstention",
                "wrong_result",
                "mismatch",
                "unanswerable_attempt",
                "missed",
                "abstained",
            }
            for r in items
        )
    usage = report.read(report.RESULTS / "p91/costs.csv")
    assert sum(int(r["calls"]) for r in usage) == 37191
    assert sum(Decimal(r["usd"]) for r in usage) == Decimal("15.04222203")


def test_full_repair_reuses_every_p91_outcome_and_position():
    runs = {r.name: r for r in report.load()}
    full, trial = runs["full"], runs["full-repair"]
    base = "h10_nodoc"
    assert sum(map(len, trial.cells.values())) == 20025
    for dataset in report.DATASETS:
        source = full.resolve(dataset, base)
        expected = full.cells[dataset, source]
        assert trial.cells[dataset, base] == {
            q: dict(row, config=base) for q, row in expected.items()
        }
        for arm in ("repair", "cpt_noval"):
            _, _, ex, refusals = trial.pair(dataset, arm, base)
            assert ex.keys() | refusals.keys() == expected.keys()
            if arm == "repair":
                assert (0, 1) not in [*ex.values(), *refusals.values()]


@pytest.mark.parametrize(
    "module,changes,refusal_changes",
    [("repair.py", (12, 0), (2, 0)), ("values.py", (126, 82), (18, 34))],
)
def test_full_repair_decisions_use_both_health_criteria(
    module, changes, refusal_changes
):
    components = report.read(report.ROOT / "ablation/components.csv")
    (row,) = [r for r in components if r["module"] == module]
    (trial,) = [r for r in report.load() if r.name == "full-repair"]
    blocks, answers, refusals = [], [], []
    for dataset in report.HEALTH:
        _, _, ex, declined = trial.pair(dataset, row["on"], row["off"])
        blocks.append(trial.blocks(dataset, ex))
        answers.extend(ex.values())
        refusals.extend(declined.values())
    assert (len(answers), len(refusals)) == (3733, 1408)
    assert (answers.count((1, 0)), answers.count((0, 1))) == changes
    assert (refusals.count((1, 0)), refusals.count((0, 1))) == refusal_changes
    _, low, _ = report.mean_effect(blocks)
    delta = sum(a - b for a, b in refusals)
    assert low > 0
    assert row["decision"] == ("fica" if 100 * delta >= -len(refusals) else "sai")


def test_disjoint_p91_pairs_and_frozen_estimates():
    rows = report.read(report.RESULTS / "p91/contrasts.csv")
    assert len(rows) == 3 * 42
    for split, expected in (
        ("full", 0.552305),
        ("development", -0.0625),
        ("other", 0.45685),
    ):
        pairs = [
            r
            for r in rows
            if r["split"] == split
            and r["rq"] == "RQ5"
            and r["control"] == "d1"
            and (
                r["dataset"] in report.EHR
                or (r["dataset"] == "sihrd9" and r["arm"] == "h14_nodoc")
            )
        ]
        assert len(pairs) == 4
        assert mean(float(r["delta_pp"]) for r in pairs) == pytest.approx(
            expected, abs=0.00005
        )
    effects = report.read(report.RESULTS / "effects.csv")
    (vote,) = [r for r in effects if r["run"] == "full" and r["vote_decision"]]
    assert (
        vote["delta_pp"],
        vote["low"],
        vote["high"],
        vote["refusal_pp"],
        vote["vote_decision"],
    ) == ("1.17", "-0.01", "2.36", "-1.36", "sai")


def test_active_panel_retains_capture_and_local_goal():
    from ablation.panel_sync import live_panel, live_goal, EMPTY

    private = b'    const capture={"scores":17};'
    public = b"new\n" + EMPTY
    assert live_panel(public, b"old\n" + private) == b"new\n" + private
    with pytest.raises(ValueError):
        live_panel(private, public)
    with pytest.raises(ValueError):
        live_panel(public, private + b"\n" + private)
    with pytest.raises(ValueError):
        live_goal(b"new", b"manual")
    surround = b"intro\n" + live_goal(b"old", None) + b"notes"
    assert (
        live_goal(b"new", surround) == b"intro\n" + live_goal(b"new", None) + b"notes"
    )


def test_full_table_and_intervals_match_both_designs():
    paper = (report.ROOT / "paper/generalization/main.tex").read_text()
    table = paper.split(r"\label{tab:integral}")[1].split(r"\bottomrule")[0]
    run = next(r for r in report.load() if r.name == "full")
    for d, label in report.LABELS.items():
        pairs = run.pair(d, "h14_nodoc", "d1")[2]
        counts = report.tally(pairs)
        both = report.tally(run.pair(d, "h14", "d1")[2])["new"]
        cells = [
            label,
            len(pairs),
            counts["old"],
            both,
            counts["new"],
            counts["gains"],
            counts["losses"],
        ]
        assert " & ".join(map(str, cells)) + r" \\" in table

    shared = report.read(report.RESULTS / "p91/rq5.csv")[0]
    assert shared["split"] == "full"
    assert (
        f"${float(shared['low_pp']):+.2f}$ to ${float(shared['high_pp']):+.2f}$"
        in paper
    )
    effects = report.read(report.RESULTS / "effects.csv")
    for row in effects:
        if row["run"] == "full" and row["rq"] == "RQ5" and row["population"] == "ehr":
            assert float(row["delta_pp"]) == round(float(shared["ehr_pp"]), 2)
            assert f"${float(row['low']):+.2f}$ to ${float(row['high']):+.2f}$" in paper


def test_every_archived_pair_matches_the_public_positions():
    runs = {r.name: r for r in report.load()}
    for r in report.read(report.RESULTS / "p91/contrasts.csv"):
        name = r["dataset"]
        sample = runs["triage"].cells[name, "h10_nodoc"]
        _, _, ex, refused = runs["full"].pair(name, r["arm"], r["control"])
        for pairs, total, prefix in (
            (ex, "answerable", ""),
            (refused, "unanswerable", "refusal_"),
        ):
            outcomes = [
                pair
                for q, pair in pairs.items()
                if r["split"] == "full"
                or (q in sample) == (r["split"] == "development")
            ]
            assert len(outcomes) == int(r[total])
            assert outcomes.count((1, 0)) == int(r[prefix + "gains"])
            assert outcomes.count((0, 1)) == int(r[prefix + "losses"])
        assert float(r["delta_pp"]) == pytest.approx(
            100 * (int(r["gains"]) - int(r["losses"])) / int(r["answerable"]), abs=1e-6
        )
