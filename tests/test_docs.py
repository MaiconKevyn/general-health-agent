"""Documents point to things that exist, and the manuscript to published numbers."""

from collections import Counter
from pathlib import Path
import re

from ablation import report

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper/generalization"
TEX = (PAPER / "main.tex").read_text()


def anchors(path):
    for title in re.findall(r"^#+ (.+)$", path.read_text(), re.M):
        plain = re.sub(r"[^\w\- ]", "", re.sub(r"\]\([^)]*\)", "", title).lower())
        yield plain.replace(" ", "-")


def test_local_links_resolve():
    files = [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), PAPER / "README.md"]
    assert len(files) >= 7
    for path in files:
        text = re.sub(r"```.*?```", "", path.read_text(), flags=re.S)
        for link in re.findall(r"\]\(([^)\s]+)\)", text):
            if re.match(r"https?:", link):
                continue
            name, _, anchor = link.partition("#")
            target = path.parent / name if name else path
            assert target.exists(), f"{path.name}: {link}"
            if anchor:
                assert anchor in set(anchors(target)), f"{path.name}: {link}"


def test_bibliography_is_complete():
    bib = (PAPER / "references.bib").read_text()
    keys = re.findall(r"^@(?!IEEEtranBSTCTL)\w+\{([^,]+),", bib, re.M)
    cited = {
        k for group in re.findall(r"\\cite\{([^}]+)\}", TEX) for k in group.split(",")
    }
    assert len(keys) == len(set(keys)) and set(keys) == cited
    title = re.search(r"\\title\{([^}]+)\}", TEX)[1].replace("~", " ")
    assert title in (PAPER / "README.md").read_text()
    place = re.search(r"`(Solaris/Papers/[^`]+)`", (PAPER / "README.md").read_text())[1]
    assert f'/{place}"' in (ROOT / "AGENTS.md").read_text()


def development():
    (run,) = [r for r in report.load() if r.name == "development"]
    return run


def test_development_table_matches_the_outcomes():
    run = development()
    table = TEX.split(r"\label{tab:development}")[1].split(r"\bottomrule")[0]
    totals = Counter()
    for dataset, name in report.LABELS.items():
        cells = {a: run.cells[dataset, a].values() for a in ("d1", "h7", "h8", "h10")}
        cells["h14"] = run.cells[dataset, "h14"].values()
        ex = run.pair(dataset, "h14", "d1")[2].values()
        row = [len(ex), 100 - len(ex)]
        for items in cells.values():
            row.append(sum(int(r["correct"]) for r in items if r["answerable"] == "1"))
        row += [list(ex).count((1, 0)), list(ex).count((0, 1))]
        assert " & ".join([name, *map(str, row)]) + r" \\" in table
        totals.update(dict(enumerate(row)))
    assert " & ".join(["Total", *map(str, totals.values())]) + r" \\" in table


def test_refusals_profiles_and_joins_match_the_outcomes():
    run = development()

    def refusals(config, datasets):
        return sum(
            int(r["correct"])
            for d in datasets
            for r in run.cells[d, config].values()
            if r["answerable"] == "0"
        )

    full, base = (refusals(c, report.DATASETS) for c in ("h14", "d1"))
    assert f"H.14 correctly refused {full} of 86" in TEX
    assert f"compared with {base} for D.1" in TEX
    pairs = [run.pair(d, "h4", "d1")[2].values() for d in report.HEALTH]
    gains = sum(list(p).count((1, 0)) for p in pairs)
    losses = sum(list(p).count((0, 1)) for p in pairs)
    assert f"gained {gains} matches and lost {losses} in health" in TEX
    before, after = (refusals(c, report.HEALTH) for c in ("d1", "h4"))
    assert f"Correct refusals fell from {before} to {after} of 86" in TEX
    joins = list(run.pair("sihrd9", "f4", "f3")[2].values())
    assert (joins.count((1, 0)), joins.count((0, 1))) == (3, 4)


def test_joint_selection_result_matches_paper():
    trial = next(run for run in report.load() if run.name == "selection")

    def summed(arm, answerable, column="correct"):
        return sum(
            int(r[column])
            for d in report.HEALTH
            for r in trial.cells[d, arm].values()
            if int(r["answerable"]) == answerable
        )

    baseline, draft, final = "d1", "selected-draft", "selected-v1"
    assert f"from {summed(baseline, 1):,} to {summed(draft, 1):,}" in TEX
    assert f"recovered {summed(final, 1) - summed(draft, 1)} matches" in TEX
    assert f"from {summed(baseline, 0):,} to {summed(final, 0):,} of 1,408" in TEX
    assert (
        f"from {summed(baseline, 1, 'refused')} to {summed(final, 1, 'refused')}" in TEX
    )
    for r in report.read(report.RESULTS / "effects.csv"):
        if r["run"] == "selection" and r["rq"] == "RQ5":
            assert f"${r['delta_pp']}$" in TEX
            assert f"${r['low']}$ to ${float(r['high']):+.2f}$" in TEX
    assert (
        "remains unmeasured"
        not in TEX.split("Providing candidate values")[1].split("Cost and uncertainty")[
            0
        ]
    )


def test_paired_investigation_evidence_in_manuscript():
    trial = next(r for r in report.load() if r.name == "investigation")
    arm, control = "investigation-v1", "investigation-control"
    effects = report.read(report.RESULTS / "effects.csv")
    effect = next(
        r for r in effects if r["intervention"] == arm and r["control"] == control
    )
    new = old = 0
    for d in report.HEALTH:
        pairs = trial.pair(d, arm, control)[2]
        new += sum(a for a, b in pairs.values())
        old += sum(b for a, b in pairs.values())
    assert f"{new} versus {old} matches" in TEX
    assert f"${float(effect['delta_pp']):+.2f}$ points" in TEX
    assert f"${effect['low']}$ to ${float(effect['high']):+.2f}$" in TEX
    coverage = report.read(report.RESULTS / "investigation/coverage.csv")
    assert (
        f"{sum(int(r['band']) for r in coverage)} returned at least one count range"
        in TEX
    )
    assert (
        f"{sum(int(r['suppressed']) for r in coverage)} had all counts suppressed"
        in TEX
    )


def test_third_query_screen_matches_public_outcomes():
    trial = next(r for r in report.load() if r.name == "reconstruction")
    new, base, control = (
        "investigation-v2",
        "investigation-v1",
        "investigation-v2-control",
    )
    data = report.read(report.RESULTS / "reconstruction/coverage.csv")
    active = [
        row for row in data if row["arm"] == new and row["dataset"] in report.HEALTH
    ]
    pairs = [
        pair for d in report.HEALTH for pair in trial.pair(d, new, base)[2].values()
    ]
    successes = [
        (d, q)
        for d in report.HEALTH
        for q, pair in trial.pair(d, new, base)[2].items()
        if pair == (1, 0)
    ]
    assert successes == [
        (d, q)
        for d in report.HEALTH
        for q, pair in trial.pair(d, control, base)[2].items()
        if pair == (1, 0)
    ]
    assert len(successes) == 1 and successes[0][0] == "sihrd9"
    assert sum(int(row["apply"]) for row in active) == 4
    assert pairs.count((0, 1)) == 2
    assert (
        f"one of {sum(int(row['double_errors']) for row in active)} shared errors"
        in TEX
    )
    assert f"leaving {sum(a for a, b in pairs)} of {len(pairs)}" in TEX
    effect = next(
        r
        for r in report.read(report.RESULTS / "effects.csv")
        if r["intervention"] == new and r["control"] == base
    )
    assert "$" + effect["delta_pp"] + "$ points versus the previous choice" in TEX
    assert f"${effect['low']}$ to ${float(effect['high']):+.2f}$" in TEX


def test_shared_error_screen_in_paper_is_diagnostic():
    from ablation import detection_results as study

    metrics = report.read(study.ROOT / "metrics.csv")
    data = {
        (r["cohort"], r["arm"]): r
        for r in metrics
        if r["dataset"] == "total" and r["rule"] == "budget"
    }
    a, b, h = [data["health", x] for x in (study.ACTIVE, study.CONTROL, "h21")]
    assert (
        f"{a['hits']} of {a['targets']} shared errors with local aggregate checks, {b['hits']} using structure alone and {h['hits']} under H.21"
        in TEX
    )
    lost = int(h["hits"]) + int(a["outside_hits"]) - int(a["hits"])
    assert (
        f"added {a['outside_hits']} errors missed by H.21 and displaced {lost}" in TEX
    )
    all_sets = data["all", study.ACTIVE]
    assert all_sets["hits"] == data["all", study.CONTROL]["hits"]
    assert (
        f"both rankings found {all_sets['hits']} shared errors in {all_sets['selected']} slots. No answers changed."
        in TEX
    )


def test_selective_correction_in_manuscript_matches_the_primary_queue():
    from ablation.protect import PERMISSIVE, PROTECTED, STRUCTURAL
    from ablation.protection_results import BASE

    usage = report.read(report.RESULTS / "protection/usage.csv")
    calls = sum(int(r["calls"]) for r in usage)
    cost = sum(float(r["usd"]) for r in usage)
    assert f"{calls} calls, estimated US\\${cost:.3f}" in TEX
    rows = report.read(report.RESULTS / "protection/coverage.csv")
    proposals = {
        cohort: sum(
            int(r["executable"])
            for r in rows
            if r["cohort"] == cohort and r["arm"] == PERMISSIVE
        )
        for cohort in ("all", "health")
    }
    assert f"blocked all {proposals['all']} executable proposals" in TEX
    assert f"Accepting all {proposals['health']} proposals" in TEX
    assert all(
        int(r["applied"]) == 0 for r in rows if r["arm"] in (PROTECTED, STRUCTURAL)
    )
    primary = next(r for r in report.load() if r.name == "protection-health")
    pairs = [
        p for d in report.HEALTH for p in primary.pair(d, PERMISSIVE, BASE)[2].values()
    ]
    assert f"retained {sum(b for a, b in pairs)} of {len(pairs)} health matches" in TEX
    assert f"yielded {sum(a for a, b in pairs)} of {len(pairs)}" in TEX
    assert pairs.count((1, 0)) == 3 and pairs.count((0, 1)) == 1
    assert "three gains and one loss" in TEX
