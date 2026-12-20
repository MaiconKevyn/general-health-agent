import csv
import shutil

import pytest

from research.tables import DEFAULT, aggregate, paired, tables, verify


def test_reference_tables(tmp_path):
    destination = tmp_path / "tables"
    verify(DEFAULT, destination)
    with (destination / "metrics.csv").open() as stream:
        metrics = list(csv.DictReader(stream))
    assert len(metrics) == 9
    for variant, expected in zip(("a", "b", "b2"), (1471, 1551, 1582), strict=True):
        group = [r for r in metrics if r["variant"] == variant]
        assert sum(int(r["n"]) for r in group) == 2697
        assert sum(int(r["answerable"]) for r in group) == 2465
        assert sum(int(r["correct_sql"]) for r in group) == expected
    with pytest.raises(FileExistsError):
        verify(DEFAULT, destination)


def test_reference_detects_changed_outcomes(tmp_path):
    shutil.copy(DEFAULT / "manifest.json", tmp_path)
    (tmp_path / "outcomes.csv").write_text("missing")
    with pytest.raises(ValueError, match="Changed outcomes"):
        verify(tmp_path)


def test_reject_duplicate_and_incomplete():
    lines = (DEFAULT / "outcomes.csv").read_bytes().splitlines(keepends=True)
    with pytest.raises(ValueError, match="duplicate"):
        tables(b"".join(lines[:2] + lines[1:]))
    with pytest.raises(ValueError, match="Incomplete"):
        tables(b"".join(lines[:-1]))


def test_pair_alignment():
    case = dict(
        dataset="bird", ordinal="1", db="example", answerable="1", status="missed"
    )
    with pytest.raises(ValueError, match="Misaligned"):
        paired([case], [dict(case, db="other")])


def test_reliability_counts_sql_error_on_unsupported_question():
    base = dict(elapsed_s="1", input="1", output="1", usd="0")
    rows = [
        dict(base, status=status, answerable=answerable)
        for status, answerable in (
            ("correct_abstention", "0"),
            ("sql_error", "0"),
            ("missed", "1"),
            ("correct_sql", "1"),
            ("invalid", "1"),
        )
    ]
    metrics = aggregate(rows)
    assert metrics["rs0"] == 40
    assert metrics["rs10"] == -360
    assert metrics["coverage_pct"] == 40
    assert metrics["recall_abstention_pct"] == 50


@pytest.mark.integration
def test_replay_isolated_and_detects_tampering(tmp_path, monkeypatch):
    from healthbench.prepare import SPIDER, digest
    from healthbench.run import save, validate
    from healthbench.score import evaluate_all
    from research import replay
    from research.tables import sha

    if not SPIDER.exists():
        pytest.skip("run healthbench.prepare")
    case = replay.load("spider")[0]
    source = tmp_path / "baseline"
    source.mkdir()
    validate(source, [case])
    cfg = {k: digest(source / f"{k}.json") for k in ("audit", "dataset")}
    save(source / "config.json", cfg)
    (source / "predictions").mkdir()
    prediction = source / "predictions" / f"{case.key}.json"
    save(
        prediction,
        dict(
            key=case.key,
            sql=case.gold,
            elapsed_s=1,
            usage={},
            model="fake",
            tier="test",
        ),
    )
    report = evaluate_all(source, 1)
    expected = dict(
        protocol=cfg,
        predictions=sha(digest(prediction).encode()),
        scorer=report["scorer_sha256"],
        cases_csv=digest(source / "cases.csv"),
        summary=digest(source / "summary.json"),
    )
    save(tmp_path / "manifest.json", {"runs": {"a": expected}})
    monkeypatch.setattr(replay, "verify", lambda study: None)
    monkeypatch.setattr(replay, "load", lambda dataset: [case])
    monkeypatch.setattr(replay, "SIZES", {"spider": 1})
    monkeypatch.setattr(replay, "study_variants", lambda manifest: {"a": "baseline"})
    out = tmp_path / "fresh"
    replay.replay(tmp_path, tmp_path, out, 1)
    with pytest.raises(FileExistsError):
        replay.replay(tmp_path, tmp_path, out, 1)
    save(out / "baseline" / "predictions" / prediction.name, {})
    assert sha(digest(prediction).encode()) == expected["predictions"]
    with pytest.raises(ValueError, match="Changed predictions"):
        replay.replay(tmp_path, out, None, 1)


def test_replay_reports_status_drift(tmp_path):
    from healthbench.datasets import Case
    from research.replay import status_changes

    case = Case("bird", "id", tmp_path, "question", "gold")
    (tmp_path / "outcomes.csv").write_text(
        "variant,dataset,ordinal,status\nb2,bird,1,sql_error\n"
    )
    (tmp_path / "cases.csv").write_text("key,status\nbird-id,wrong_result\n")
    assert list(status_changes(tmp_path, "b2", tmp_path, [case])) == [
        "b2/bird ordinal 1: sql_error -> wrong_result"
    ]


def test_three_condition_patterns_distinguish_old_and_new_hits():
    from research.ablation import patterns

    groups = {}
    for v, statuses in {
        "b": ["wrong_result", "missed", "correct_abstention"],
        "b1": ["correct_sql", "wrong_result", "unanswerable_attempt"],
        "b2": ["correct_sql", "correct_sql", "correct_abstention"],
    }.items():
        groups[v, "ehrsql"] = [
            {"answerable": "1" if i < 2 else "0", "status": status}
            for i, status in enumerate(statuses)
        ]
    rows = patterns(groups, ["ehrsql"])
    assert [(r["answerable"], r["b"], r["b1"], r["b2"]) for r in rows if r["n"]] == [
        ("1", 0, 0, 1),
        ("1", 0, 1, 1),
        ("0", 1, 0, 1),
    ]


def test_study_schema_rejects_missing_controls():
    from research.tables import VARIANTS, study_variants

    with pytest.raises(ValueError, match="design"):
        study_variants({"schema_version": 2, "runs": VARIANTS})


def test_four_condition_export_and_historical_alignment():
    from research.tables import ABLATION_STUDY

    verify(ABLATION_STUDY)
    with (DEFAULT / "outcomes.csv").open() as fp:
        old = list(csv.DictReader(fp))
    with (ABLATION_STUDY / "outcomes.csv").open() as fp:
        current = list(csv.DictReader(fp))
    assert len(current) == 10788
    assert [r for r in current if r["variant"] != "b1"] == old
    with (ABLATION_STUDY / "patterns.csv").open() as fp:
        patterns = list(csv.DictReader(fp))
    with (ABLATION_STUDY / "paired.csv").open() as fp:
        pairs = list(csv.DictReader(fp))
    assert len(pairs) == 42
    for r in pairs:
        if r["before"] == "a":
            continue
        selected = [
            p
            for p in patterns
            if r["dataset"] == p["dataset"]
            and (
                r["subset"] == "all"
                or (r["subset"] == "answerable") == (p["answerable"] == "1")
            )
        ]
        assert sum(int(p["n"]) for p in selected) == int(r["n"])
        for metric, change in (("gained", "01"), ("lost", "10")):
            assert sum(
                int(p["n"])
                for p in selected
                if p[r["before"]] + p[r["after"]] == change
            ) == int(r[metric])


@pytest.mark.integration
def test_ablation_diagnostics():
    from research.cohorts import clinical_subsets
    from research.tables import ABLATION_STUDY, ROOT

    if not (ROOT / "data/raw/ehrsql/data/mimic_iv/valid/annotated.json").exists():
        pytest.skip("run healthbench.prepare")
    assert (
        clinical_subsets(ABLATION_STUDY)
        == (ABLATION_STUDY / "clinical-subsets.csv").read_bytes()
    )
