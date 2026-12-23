import sqlite3
from contextlib import closing

import pytest

from research import priority9_review as review
from research.ablation_runner.store import Journal


def test_incomplete_cannot_read_scores(tmp_path, monkeypatch):
    path = tmp_path / "journal.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.execute("create table events(kind,key,context,payload,digest)")
        log = Journal(db, tmp_path)
        log.once("config", "r1", {}, lambda: {"scope": "full"})
        log.put("complete", "generation", log.identity, True)
        db.execute("insert into events values('score','x','','','')")
        db.commit()
    before = path.read_bytes()
    monkeypatch.setattr(review, "cohort", lambda *args: None)
    with pytest.raises(ValueError, match="incomplete"):
        review.review(tmp_path, tmp_path)
    assert path.read_bytes() == before


def test_health_means_exclude_documented_chain_and_keep_splits():
    def row(name, effect, doc=False):
        def delta(value):
            return {"ex": {"delta_pp": value}}

        return dict(
            dataset=name,
            rq="RQ5",
            control="d1",
            scope="documented" if name == "sihrd9" else "undocumented",
            intervention="h14_nodoc" if name == "sihrd9" and not doc else "h14",
            **delta(effect),
            development=delta(2 * effect),
            other=delta(-effect),
        )

    rows = [
        row("sihrd9", 10),
        row("ehrsql", 1),
        row("eicu", 2),
        row("mimic_iii", 3),
        row("sihrd9", 99, True),
    ]
    assert review.aggregate(rows)["rq5_mean_pp"] == {
        "full": {"health": 4, "ehr": 2},
        "development": {"health": 8, "ehr": 4},
        "other": {"health": -4, "ehr": -2},
    }
    with pytest.raises(ValueError, match="Missing"):
        review.aggregate(rows[1:])
