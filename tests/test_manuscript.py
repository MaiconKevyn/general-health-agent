"""Check the pre-FAMOUS tables I–IV and VI. See test_famous.py for the current layout."""

import csv
import re

from research.tables import COMBINED, COMBINED_STUDY, PROJECTION_STUDY, ROOT
from research.transfer_tables import STUDY as TRANSFER, verify as verify_transfer

PAPER = (ROOT / "paper/history/2026-12-20-mini.tex").read_text(encoding="utf-8")


def metrics(dataset):
    with (COMBINED_STUDY / "metrics.csv").open(newline="") as stream:
        rows = {
            r["variant"]: r for r in csv.DictReader(stream) if r["dataset"] == dataset
        }
    return [rows[v] for v in COMBINED]


def cells(block):
    before, body = PAPER.split(f"% BEGIN {block}\n")
    assert before
    body, _ = body.split(f"% END {block}\n")
    result = {}
    for row in body.splitlines():
        if row.strip() == r"\midrule":
            continue
        assert row.endswith(r"\\")
        key, *values = [value.strip() for value in row[:-2].split("&")]
        assert key not in result
        result[key] = values
    return result


def test_manuscript_execution_accuracy():
    expected = {}
    for name, label in (
        ("spider", "Spider"),
        ("bird", "BIRD"),
        ("ehrsql", "EHRSQL"),
    ):
        rows = metrics(name)
        (n,) = {int(r["answerable"]) for r in rows}
        hits = [int(r["correct_sql"]) for r in rows]
        assert f"{label} ({n:,})" in PAPER
        for variant, h in zip(
            ("A", "B", "B.1", "B.2", "C.1", "C.2", "C.3"), hits, strict=True
        ):
            count = rf"\textbf{{{h}}}" if h == max(hits) else str(h)
            expected.setdefault(variant, []).append(f"{count} ({100 * h / n:.2f})")
    assert cells("EX") == expected


def test_manuscript_clinical_reliability():
    expected = {}
    for label, r in zip(
        ("A", "B", "B.1", "B.2", "C.1", "C.2", "C.3"), metrics("ehrsql"), strict=True
    ):
        assert int(r["invalid"]) == 0
        n, ans, hit, missed, declined = (
            int(r[k])
            for k in ("n", "answerable", "correct_sql", "missed", "correct_abstention")
        )
        correct = hit + declined
        errors = n - correct - missed
        expected[label] = [
            str(hit),
            str(ans - hit - missed),
            str(missed),
            str(declined),
            str(n - ans - declined),
            f"{100 * (n - declined - missed) / n:.2f}",
            f"{100 * correct / n:.2f}",
            "$" + f"{100 * (correct - 10 * errors) / n:.2f}" + "$",
        ]
    assert cells("RELIABILITY") == expected


def test_manuscript_reference_keys():
    keys = re.findall(r"\\bibitem\{([^}]+)\}", PAPER)
    cited = {
        key
        for group in re.findall(r"\\cite\{([^}]+)\}", PAPER)
        for key in group.split(",")
    }
    assert len(keys) == len(set(keys))
    assert set(keys) == cited


def test_manuscript_paired_contrasts():
    with (COMBINED_STUDY / "paired.csv").open() as fp:
        rows = list(csv.DictReader(fp))
    expected = {}
    labels = {"b": "B", "b1": "B.1", "b2": "B.2", "c1": "C.1", "c2": "C.2", "c3": "C.3"}
    for earlier, later in (
        ("b", "b1"),
        ("b1", "b2"),
        ("b1", "c1"),
        ("b1", "c2"),
        ("b1", "c3"),
        ("c1", "c3"),
        ("c2", "c3"),
    ):
        label = labels[later] + " $-$ " + labels[earlier]
        expected[label] = []
        for dataset in ("spider", "bird", "ehrsql"):
            (r,) = [
                x
                for x in rows
                if (x["dataset"], x["subset"], x["before"], x["after"])
                == (dataset, "answerable", earlier, later)
            ]
            delta = 100 * (int(r["gained"]) - int(r["lost"])) / int(r["n"])
            expected[label].extend([r["gained"], r["lost"], f"{delta:+.2f}"])
    assert cells("PAIRED") == expected


def test_manuscript_ranking():
    with (COMBINED_STUDY / "ranking.csv").open() as fp:
        selected = {
            r["variant"]: r for r in csv.DictReader(fp) if r["subset"] == "dense_rank"
        }
    with (COMBINED_STUDY / "clinical-subsets.csv").open() as fp:
        clinical = {r["subset"]: r for r in csv.DictReader(fp)}
    expected = {}
    for v, label in zip(
        COMBINED, ("A", "B", "B.1", "B.2", "C.1", "C.2", "C.3"), strict=True
    ):
        expected[label] = [
            selected[v]["dense_sql"],
            selected[v]["dense_correct"],
            clinical["dense_rank"][v],
            clinical["no_dense_rank"][v],
        ]
    assert cells("RANKING") == expected
    c2 = selected["c2"]
    assert (
        f"recovered {c2['first_gain']} of {c2['wrong_extra_columns']} mismatches"
        in PAPER
    )
    assert int(c2["first_loss"]) == 0


def test_manuscript_residual_probes():
    folder = ROOT / "docs/diagnostico-baseline-b1"
    with (folder / "intervencoes.csv").open(newline="") as stream:
        probes = {(r["dataset"], r["probe"]): r for r in csv.DictReader(stream)}
    with (folder / "grupos.csv").open(newline="") as stream:
        groups = list(csv.DictReader(stream))
    total = sum(int(r["n"]) for r in groups)
    persistent = sum(int(r["never_correct"]) for r in groups)
    assert f"B.1 made {total} errors" in PAPER
    assert f"{persistent} occurred in all four configurations" in PAPER
    clinical = {key: r for (dataset, key), r in probes.items() if dataset == "ehrsql"}
    assert f"Projection alone recovered {clinical['metric']['gained']} answers" in PAPER
    assert f"ranking alone recovered {clinical['rank']['gained']}" in PAPER
    pair = clinical["rank_metric_all"]
    assert pair["lost"] == "0"
    assert f"combination recovered {pair['gained']} with no losses" in PAPER
    assert (
        f"Together these changes recovered {clinical['combined_rank']['gained']} of"
        in PAPER
    )
    for dataset, label in (("spider", "Spider"), ("bird", "BIRD")):
        lost = probes[dataset, "first"]["lost"]
        assert f"{lost} correct {label} answers" in PAPER


def test_clinical_projection_claims():
    with (PROJECTION_STUDY / "projection-width.csv").open() as stream:
        width = next(
            row
            for row in csv.DictReader(stream)
            if row["dataset"] == "ehrsql" and row["subset"] == "all"
        )
    with (PROJECTION_STUDY / "clinical-subsets.csv").open() as stream:
        cohorts = {r["subset"]: r for r in csv.DictReader(stream)}
    assert f"Among {width['n']} questions on which both queries executed" in PAPER
    assert (
        f"matching width increased from {width['b1_width_ok']} to {width['c1_width_ok']}"
        in PAPER
    )
    assert (
        f"Of {width['width_fixed']} cases where C.1 restored the expected width, {width['ex_gains_fixed']}"
        in PAPER
    )
    recovered = cohorts["b1_measure_errors"]
    assert f"Of {recovered['n']} B.1 errors" in PAPER
    assert f"matching result for {recovered['c1']}" in PAPER
    assert f"C.1 answered {cohorts['unit_average']['c1']} correctly" in PAPER


def test_combined_text_matches_paired_counts():
    with (COMBINED_STUDY / "factorial.csv").open() as f:
        (interaction,) = [
            r
            for r in csv.DictReader(f)
            if r["dataset"] == "ehrsql" and r["answerable"] == "1"
        ]
    assert f"={interaction['additive']}$ correct answers" in PAPER
    delta = int(interaction["interaction"])
    assert (
        f"$+{delta}$ answers ($+{100 * delta / int(interaction['n']):.2f}$ percentage points)"
        in PAPER
    )
    with (COMBINED_STUDY / "patterns.csv").open() as f:
        groups = [
            r
            for r in csv.DictReader(f)
            if r["dataset"] == "ehrsql" and r["answerable"] == "1"
        ]
    neither = [r for r in groups if r["c1"] == r["c2"] == "0"]
    both = [r for r in groups if r["c1"] == r["c2"] == "1"]
    recovered = sum(int(r["n"]) for r in neither if r["c3"] == "1")
    lost = sum(int(r["n"]) for r in both if r["c3"] == "0")
    assert (
        f"Of the {sum(int(r['n']) for r in neither)} clinical questions missed by both C.1 and C.2, C.3 answered {recovered} correctly"
        in PAPER
    )
    assert (
        f"It lost {lost} of the {sum(int(r['n']) for r in both)} both answered correctly"
        in PAPER
    )
    with (COMBINED_STUDY / "by_database.csv").open() as f:
        bird = {
            r["variant"]: r
            for r in csv.DictReader(f)
            if r["dataset"] == "bird" and r["db"] == "thrombosis_prediction"
        }
    assert (
        f"{bird['c3']['correct_sql']} matches in {bird['c3']['n']} questions for C.3 versus {bird['b1']['correct_sql']} for B.1"
        in PAPER
    )


def test_external_execution_table():
    with (TRANSFER / "metrics.csv").open() as stream:
        results = {(r["dataset"], r["variant"]): r for r in csv.DictReader(stream)}
    expected = {}
    for v in COMBINED:
        label = v[0].upper() + ("." + v[1:] if len(v) > 1 else "")
        expected[label] = []
        for db in ("eicu", "mimic_iii"):
            row = results[db, v]
            n, ans, hits, declined, missed = (
                int(row[k])
                for k in (
                    "n",
                    "answerable",
                    "correct_sql",
                    "correct_abstention",
                    "missed",
                )
            )
            assert int(row["invalid"]) == 0
            f1 = 200 * hits / (n - declined - missed + ans)
            expected[label].extend(
                [str(hits), f"{100 * hits / ans:.2f}", str(declined), f"{f1:.2f}"]
            )
    assert cells("TRANSFER") == expected
    assert "25,046" in PAPER and "6,275" in PAPER and "34 SQLite databases" in PAPER
    with (TRANSFER / "paired.csv").open() as stream:
        contrasts = [
            r
            for r in csv.DictReader(stream)
            if (r["before"], r["after"], r["subset"]) == ("a", "c3", "answerable")
        ]
    assert len(contrasts) == 2
    for row in contrasts:
        for key in ("delta_pp", "lo95", "hi95"):
            assert f"{float(row[key]):.2f}" in PAPER


def test_transfer_reproduction():
    verify_transfer()


def test_transfer_failure_bound_and_subgroups():
    with (TRANSFER / "outcomes.csv").open() as stream:
        cases = [r for r in csv.DictReader(stream) if r["answerable"] == "1"]
    bounds = []
    errors = []
    for db in ("eicu", "mimic_iii"):
        subset = [r for r in cases if r["dataset"] == db]
        errors.append(
            sum(r["variant"] == "a" and r["status"] == "sql_error" for r in subset)
        )
        net = 0
        for shared in ("0", "1"):
            group = [r for r in subset if r["shared"] == shared]
            a, c3 = [[r for r in group if r["variant"] == v] for v in ("a", "c3")]
            assert len(a) == len(c3) > 0
            delta = sum(r["status"] == "correct_sql" for r in c3) - sum(
                r["status"] == "correct_sql" for r in a
            )
            assert (
                f"{100 * delta / len(a):.2f} on " in PAPER
                or f"{100 * delta / len(a):.2f} points on " in PAPER
            )
            net += delta
        bounds.append(net - errors[-1])
    assert f"{errors[0]} on eICU, {errors[1]} on MIMIC-III" in PAPER
    assert f"{bounds[0]} and {bounds[1]} matches" in PAPER
