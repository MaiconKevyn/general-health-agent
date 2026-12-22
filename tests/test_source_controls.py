import sqlite3
from contextlib import closing

import pytest

from research import source_controls as runner, source_control_tables as tables
from research.ablation_runner import store
from research.paper2 import Paper2


def test_rebuild_before_ranking():
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE stays (ward TEXT)")
        names = {"stays": ["ward"]}
        facts = {
            "stays": {"declared": "table"},
            "stays.ward": {
                "declared": "TEXT",
                "observed": "prefix, repeats",
                "documented": "service district",
                "inferred": "assigned unit",
            },
        }
        graph = {"edges": []}
        views = runner.indexes(conn, names, facts, graph)
        assert all(v["graph"] is graph for v in views.values())
        for view, forbidden, kept in (
            ("nodoc", "documented", "inferred"),
            ("noind", "inferred", "documented"),
        ):
            _, masked, index = views[view]["catalog"]
            assert masked["stays.ward"] == {
                k: v for k, v in facts["stays.ward"].items() if k != forbidden
            }
            assert kept in index.lookup("ward")["stays.ward"]
            assert not index.lookup(facts["stays.ward"][forbidden])
        assert "documented" in views["full"]["catalog"][2].lookup("ward")["stays.ward"]


def test_public_reconstruction_and_reuse():
    tables.verify()
    rows = tables.history.rows(tables.STUDY / "paired.csv")
    assert len(rows) == 1200
    assert all(not Paper2.unavailable(x["dataset"], x["arm"]) for x in rows)
    data = tables.merge(rows)
    assert len(data) == 600
    for r in data:
        if r["dataset"] in tables.EHR:
            assert r["h10_nodoc"] == r["h10"] and r["h14_nodoc"] == r["h14"]
    with pytest.raises(ValueError):
        tables.merge(rows[:-1] + [rows[0]])
    metrics = tables.history.rows(tables.STUDY / "metrics.csv")
    total = {r["arm"]: r for r in metrics if r["dataset"] == "total"}
    assert [int(total[a]["accepted"]) for a in tables.BASE] == [327, 346, 353]
    assert all((r["n"], r["unanswerable"]) == ("514", "86") for r in total.values())
    for r in tables.history.rows(tables.STUDY / "contrasts.csv"):
        if r["dataset"] == "total":
            a, b = total[r["arm"]], total[r["control"]]
            assert int(a["accepted"]) - int(b["accepted"]) == int(r["gains"]) - int(
                r["losses"]
            )
            assert int(a["refused"]) - int(b["refused"]) == int(
                r["refusal_gains"]
            ) - int(r["refusal_losses"])


def test_uncertain_attempt_requires_inspection(tmp_path):
    with store.journal(tmp_path / "run", dict(model="simulation", max_calls=2)) as log:
        transport = store.Transport(log)
        log.put("intent", "stage", [log.identity, {}], True)
        with pytest.raises(RuntimeError, match="Uncertain delivery"):
            transport.complete("stage", {})
        assert log.count("attempt") == 0


def test_generalization_manuscript_source_results():
    from pathlib import Path

    tex = (
        Path(__file__).resolve().parents[1] / "paper/generalization/main.tex"
    ).read_text()
    table = tex.split(r"\label{tab:controls}")[1].split(r"\bottomrule")[0]
    metrics = {
        (r["dataset"], r["arm"]): r
        for r in tables.history.rows(tables.STUDY / "metrics.csv")
    }
    pairs = {
        r["dataset"]: r
        for r in tables.history.rows(tables.STUDY / "contrasts.csv")
        if r["arm"] == "h14_nodoc" and r["control"] == "d1"
    }
    for name, label in dict(
        sihrd9="SIHRD9",
        ehrsql="MIMIC-IV",
        eicu="eICU",
        mimic_iii="MIMIC-III",
        spider="Spider",
        bird="BIRD",
        total="Total",
    ).items():
        r = pairs[name]
        assert (
            " & ".join(
                [
                    label,
                    r["n"],
                    *(metrics[name, k]["accepted"] for k in tables.ARMS),
                    r["gains"],
                    r["losses"],
                ]
            )
            + r" \\"
            in table
        )
    macro = sum(float(pairs[k]["delta_pp"]) for k in ("sihrd9", *tables.EHR)) / 4
    assert f"{macro:.2f} percentage points" in tex
    reviews = tables.history.rows(tables.STUDY / "reviews.csv")
    assert sum(int(r["active"]) for r in reviews) == 188
    assert sum(int(r["changed"]) for r in reviews if r["arm"] == "h14_nodoc") == 0
