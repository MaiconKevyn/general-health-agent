"""Test interventions on fictional SQLite inputs. No provider or clinical data needed."""

import sqlite3
from contextlib import closing

import pytest

from research import robust_run, robust_tables
from research.robust_instances import build, SCENARIOS


@pytest.fixture
def hospital(tmp_path):
    src = tmp_path / "tiny file.sqlite"
    with closing(sqlite3.connect(src)) as db:
        db.executescript("""
            CREATE TABLE icustays(subject_id INT,hadm_id INT,stay_id INT PRIMARY KEY,intime TIMESTAMP);
            INSERT INTO icustays VALUES (1,10,100,'2024-02-01 00:00:00'),(1,11,101,'2024-04-01 08:00:00'),(2,12,102,'2024-03-31 08:00:00');
            CREATE TABLE d_items(itemid INT PRIMARY KEY,label TEXT);
            INSERT INTO d_items VALUES (7,'Pulse');
            CREATE TABLE chartevents(row_id INT PRIMARY KEY,subject_id INT,hadm_id INT,stay_id INT,itemid INT,charttime TIMESTAMP,valuenum REAL);
            INSERT INTO chartevents VALUES (5,1,10,100,7,'2024-03-01 10:00:00',10),(6,1,10,100,7,'2024-03-01 11:00:00',15),(10,2,12,404,7,'2024-03-01 11:00:00',20);
            CREATE TABLE labevents(row_id INT PRIMARY KEY,valuenum REAL,charttime TIMESTAMP);
            INSERT INTO labevents VALUES (3,14,NULL);
            CREATE TABLE outputevents(row_id INT PRIMARY KEY,value REAL);
            CREATE TABLE d_icd_diagnoses(row_id INT PRIMARY KEY,long_title TEXT);
            CREATE TABLE d_icd_procedures(row_id INT PRIMARY KEY,long_title TEXT);
            CREATE TABLE d_labitems(row_id INT PRIMARY KEY,label TEXT);
            CREATE TABLE prescriptions(row_id INT PRIMARY KEY,drug TEXT,route TEXT);
            CREATE TABLE admissions(row_id INT PRIMARY KEY,admission_type TEXT,admission_location TEXT);
        """)
    return src


@pytest.mark.parametrize("scene", SCENARIOS)
def test_copy_preserves_source_and_intervention(hospital, scene, tmp_path):
    original = hospital.read_bytes()
    target = tmp_path / "copy.sqlite"
    with pytest.raises(ValueError):
        build(hospital, hospital, "mimic_iv", scene)
    changes = build(hospital, target, "mimic_iv", scene)
    assert hospital.read_bytes() == original
    assert sum(changes.values()) > 0
    with closing(sqlite3.connect(target)) as db:
        events = db.execute("select * from chartevents order by row_id").fetchall()
        assert db.execute("select charttime from labevents").fetchone() == (None,)
        if scene.startswith("day"):
            assert (
                events[0][-2]
                == {
                    "day1": "2024-02-29 10:00:00",
                    "day30": "2024-01-31 10:00:00",
                    "day365": "2023-03-02 10:00:00",
                }[scene]
            )
        if scene == "upper":
            assert db.execute("select label from d_items").fetchone() == ("PULSE",)
        if scene == "missing":
            assert [r[-1] for r in events] == [10, None, 20]
            assert db.execute("select valuenum from labevents").fetchone() == (None,)
        if scene == "ties":
            assert events[1][-2] == events[0][-2]
            assert events[2][-2] != events[0][-2]
        if scene == "duplicate":
            assert len(events) == 4 and events[-1][1:] == events[0][1:]
        if scene == "episode":
            assert len(events) == 4 and events[-1][1:] == (
                1,
                11,
                101,
                7,
                "2024-04-01 08:00:00",
                10,
            )


def test_execution_ambiguity_does_not_create_witness(monkeypatch):
    a = [(0,)]
    b = [(1,)]
    baselines = {
        "z": {"left": robust_run.fingerprint(a), "right": robust_run.fingerprint(a)}
    }

    def probe(results, process=str):
        iterator = iter(results)
        monkeypatch.setattr(robust_run, "execute", lambda *_: next(iterator))
        return robust_run.evaluate(
            {"case": "z", "gold": "a", "sql": "b"}, None, process, 30, baselines
        )

    assert probe([a, b, a, b])["detail"] == "flip_0_1"
    assert probe([a, b, a, a])["state"] == "unstable"
    assert probe([a, b, a, b], lambda _: "rounded")["state"] == "normalized"
    assert probe([a, a])["state"] == "same"
    assert probe([a + b, b + a, a + b, b + a])["state"] == "format"
    assert robust_run.difference([], [(None,)]) == "empty_null"
    assert robust_run.difference([(0,)], [(None,)]) == "pred_absent"
    assert robust_run.difference([(1.005,)], [(1.0050001,)]) == "numeric_close"
    assert robust_run.fingerprint(a + b) == robust_run.fingerprint(b + a)
    assert robust_run.fingerprint(a + b) != robust_run.fingerprint(a + b + a)


def test_panel_deduplicates_and_keeps_failure():
    assert SCENARIOS == robust_tables.SCENARIOS

    def record(state, detail=""):
        return dict(state=state, detail=detail, changed_ref="1", changed_pred="0")

    group = {k: {s: record("same") for s in SCENARIOS} for k in "abc"}
    group["a"]["upper"] = record("different", "flip_1_0")
    group["a"]["day1"] = record("different", "empty_null")
    group["b"]["ties"] = record("different", "other")
    group["c"]["episode"] = record("failure")
    counts = {r["panel"]: r for r in robust_tables.sensitivity("sample", group, group)}
    assert counts["all"]["witnesses"] == 2
    assert counts["all"]["complete"] == 2
    assert counts["all"]["flips"] == 1
    assert counts["without_upper"]["excluding_empty_null_and_close"] == 1
    assert counts["observations"]["witnesses"] == 1


def test_sql_indicators():
    from research.robust_freeze import flags

    assert flags("select min(a) from t where b='case' COLLATE NOCASE") == {
        "case_ops": 1,
        "order_limit": 0,
        "extreme": 1,
    }
    assert flags("select a from t order by b limit 1") == {
        "case_ops": 0,
        "order_limit": 1,
        "extreme": 0,
    }


def test_published_denominators_and_table():
    from research.semantic_tables import rows, STUDY as previous
    from research.tables import ROOT, csv_bytes
    from research.robust_tables import STUDY, verify, group_cases

    verify()
    pairs = rows((STUDY / "pairs.csv").read_bytes())
    base = rows((previous / "cases.csv").read_bytes())
    all_hits = {r["case"] for r in base if r["status"] == "correct_sql"}
    eligible = {r["case"] for r in base if r["case"] in all_hits and r["full"] == "1"}
    assert len(all_hits) == 2169 and len(eligible) == 2147
    assert len(pairs) == len(all_hits) * 8
    assert all(r["control"] == "stable" for r in pairs)
    with pytest.raises(ValueError):
        group_cases(csv_bytes(pairs[:-1]))
    with pytest.raises(ValueError):
        group_cases(csv_bytes(pairs[:-1] + [pairs[0]]))
    previous_witness = {r["case"] for r in base if r["test"] == "witness"}
    assert len(previous_witness) == 11
    diff = [r for r in pairs if r["case"] in eligible and r["state"] == "different"]
    assert previous_witness <= {
        r["case"] for r in diff if r["scenario"] in {"day30", "day365"}
    }
    all_results = {r["dataset"]: r for r in rows((STUDY / "summary.csv").read_bytes())}
    labels = ["mimic_iv", "eicu", "mimic_iii", "all"]
    matrix = []
    for dataset in labels:
        panel = {
            r["case"]
            for r in base
            if r["case"] in eligible and dataset in (r["dataset"], "all")
        }
        matches = {r["case"] for r in diff if r["case"] in panel}
        without_upper = {
            r["case"] for r in diff if r["case"] in panel and r["scenario"] != "upper"
        }
        line = all_results[dataset]
        assert len(panel) == int(line["eligible"])
        assert len(matches) == int(line["witnesses"])
        assert len(panel) == sum(
            int(line[k]) for k in ("witnesses", "all_same", "inconclusive")
        )
        matrix.append(
            [len(panel)]
            + [
                sum(r["case"] in panel and r["scenario"] == s for r in diff)
                for s in SCENARIOS
            ]
            + [len(matches), len(without_upper)]
        )
    paper = (ROOT / "paper/main.tex").read_text()
    table = (
        paper.split("% BEGIN ROBUSTNESS\n")[1]
        .split("% END ROBUSTNESS")[0]
        .strip()
        .splitlines()
    )
    assert [
        tuple(int(n.strip().replace(",", "")) for n in line.rstrip("\\").split("&")[1:])
        for line in table
        if line != r"\midrule"
    ] == list(zip(*matrix, strict=True))
    assert "Independent clinical review remains future work" in paper
    assert "Clinical adjudication is pending" not in paper


def test_report_offline_and_no_detail(tmp_path):
    from research.robust_report import report

    path = tmp_path / "chart.html"
    report(robust_tables.STUDY, path)
    source = path.read_text()
    assert "__SIGNATURES__" not in source and "https:" not in source
    assert "v446" not in source and "SELECT " not in source
