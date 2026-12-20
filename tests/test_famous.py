"""Check the FAMOUS tables and figures against the frozen studies."""

import csv
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEX = (ROOT / "paper/main.tex").read_text()
ARCHIVE = (ROOT / "paper/history/2026-12-20-layout-excerpts.tex").read_text()
DATASETS = dict(
    spider="Spider",
    bird="BIRD",
    mimic_iv="MIMIC-IV",
    eicu="eICU",
    mimic_iii="MIMIC-III",
)


def rows(study, name="metrics"):
    with (ROOT / f"experiments/2026-12-{study}/{name}.csv").open() as f:
        return list(csv.DictReader(f))


def table(label, manuscript=TEX):
    source = manuscript.split(r"\label{tab:" + label + "}")[1].split(r"\end{table}")[0]
    plain = re.sub(r"\\textbf\{([^}]+)\}", r"\1", source)
    return [
        [c.strip() for c in line[:-2].split("&")]
        for line in plain.splitlines()
        if line.endswith(r"\\") and "&" in line
    ]


def test_archive_and_scope():
    original = ROOT / "paper/history/2026-12-20-mini.tex"
    assert hashlib.sha256(original.read_bytes()).hexdigest() == (
        "4d0d3033907bda9299ee674d0377953db5a0c49e3f5572cfe0ccf8a86ebb8984"
    )
    assert hashlib.sha256(ARCHIVE.encode()).hexdigest() == (
        "5d1e0d7b321bc2cd13ffcca15787a8913b3433c7769080591695cf63bbbf71e9"
    )
    assert TEX.count(r"\begin{table}") == 3
    assert re.findall(r"\\label\{tab:(\w+)\}", TEX) == ["data", "robust", "ex"]
    assert "Changing models." not in TEX
    assert "D.1 validates the C.3 response locally" in TEX
    for i in (1, 2, 3):
        assert rf"\textbf{{RQ{i}.}}" in TEX
        assert TEX.count(rf"\subsection{{RQ{i}.") == 2
    assert "Independent clinical review remains future work" in TEX


def test_splits_and_clinical_decisions():
    metrics = {
        (r["dataset"], r["variant"]): r
        for r in rows("20-mini")
        if r["mode"] == "primary"
    }
    totals = [0] * 4
    for db, count in zip(DATASETS, [20, 11, 1, 1, 1], strict=True):
        luna, mini = (metrics[db, v] for v in ("luna_d1", "mini_d1"))
        n, a = int(luna["n"]), int(luna["answerable"])
        values = [count, a, n - a, n]
        totals = [x + y for x, y in zip(totals, values, strict=True)]
        label = DATASETS[db]
        assert any(
            label in row[:2] and row[2:] == [f"{v:,}" for v in values]
            for row in table("data")
        )
        if n > a:
            decisions = [
                r[k] for r in (luna, mini) for k in ("correct_abstention", "missed")
            ]
            assert [label, f"{n - a:,}", f"{a:,}", *decisions] in table(
                "semantic", ARCHIVE
            )
    assert table("data")[-1] == ["Total", "", *(f"{v:,}" for v in totals)]


def test_design_and_initial_ablation():
    scores = {
        (r["dataset"], r["variant"]): 100 * int(r["correct_sql"]) / int(r["answerable"])
        for study in ("19-c3", "19-transfer")
        for r in rows(study)
    }
    components = {
        "A": "",
        "B": "V",
        "B.1": "VA",
        "B.2": "VAP",
        "C.1": "VAO",
        "C.2": "VAR",
        "C.3": "VAOR",
        "D.1": "VAORS",
    }
    assert table("design", ARCHIVE)[1:] == [
        [label, *(r"\on" if k in enabled else "" for k in "VAPORS")]
        for label, enabled in components.items()
    ]
    expected = []
    names = ["Schema", "Values", "Output", "Plan", "Projection", "Ranking", "Combined"]
    for label, name in zip(list(components)[:-1], names, strict=True):
        v = label.lower().replace(".", "")
        values = [
            scores[db, v] for db in ("spider", "bird", "ehrsql", "eicu", "mimic_iii")
        ]
        expected.append([f"{label} {name}", *(f"{x:.2f}" for x in values)])
    assert table("ex")[2:] == expected
    for r in rows("19-c3", "factorial"):
        if r["answerable"] == "1":
            assert f"{float(r['interaction_pp']):+.2f}$" in TEX


def test_paired_transfer_and_spelling():
    for r in rows("19-transfer", "paired"):
        if (r["before"], r["after"], r["subset"]) == ("a", "c3", "answerable"):
            assert f"gained {r['gained']}" in TEX and f"lost {r['lost']}" in TEX
            assert f"{float(r['lo95']):.2f} to {float(r['hi95']):.2f}" in TEX
    iv = next(r for r in rows("19-d1", "validation") if r["dataset"] == "ehrsql")
    (interval,) = rows("19-d1", "clinical_bootstrap")
    assert f"D.1 gained {iv['gained']} and lost one" in TEX and iv["lost"] == "1"
    assert (
        f"{float(interval['delta_pp']):.2f} points ({float(interval['low_pp']):.2f} to {float(interval['high_pp']):.2f})"
        in TEX
    )
    edits = rows("19-d1-transfer", "validation")
    changed, replaced = (sum(int(r[k]) for r in edits) for k in ("changed", "replaced"))
    assert f"{replaced} spelling edits in {changed} Luna R1 external queries" in TEX


def test_figures_retain_direction_rounds_and_scorers():
    for r in rows("20-variability", "switches"):
        if (r["subset"], r["first"], r["last"]) == ("answerable", "2", "3"):
            loss, gain = int(r["worsened"]), int(r["improved"])
            assert f"{DATASETS[r['dataset']]}/{loss}/{gain}/{gain - loss:+d}/" in TEX
    runs = {(r["dataset"], r["mode"]): r for r in rows("20-variability", "intervals")}
    for r in rows("20-mini", "intervals"):
        db, mode = r["dataset"], r["mode"]
        repeated = runs[db, mode]
        values = [repeated[k] for k in ("gain_lo", "gain", "gain_hi")]
        values.extend(r[k] for k in ("mini_lo", "mini", "mini_hi"))
        intervals = "/".join(f"{float(x):.2f}" for x in values)
        assert re.search(
            rf"{DATASETS[db]}/{mode.title()}/\d/{re.escape(intervals)}", TEX
        )
