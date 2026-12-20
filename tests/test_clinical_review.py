import json
from zipfile import ZipFile
from collections import Counter

import pytest

from research import clinical_review as cr
from research import clinical_agreement as ca


def test_frozen_disjoint_sample():
    cohort = cr.sample()
    assert len(cohort) == 66
    assert Counter(r["dataset"] for r, _ in cohort.values()) == {
        "mimic_iv": 19,
        "eicu": 29,
        "mimic_iii": 18,
    }
    assert Counter(
        r["strata"] for r, g in cohort.values() if g == "counterexample"
    ) == {"boolean_hit": 6, "time_hit": 5}


def test_masking_and_html_safety():
    q, pair = cr.display_pair(
        "Patient 123-456?", "select '123-456', 'ABC'", "select '123-456', 'abc'"
    )
    assert "123-456" not in str((q, pair))
    assert "P1" in q and all("P1" in s for s in pair)
    assert "'ABC'" in pair[0] and "'abc'" in pair[1]
    with pytest.raises(ValueError):
        cr.display_pair("patient 123", "SELECT 123", "SELECT 1")
    packet, key = cr.make_packet(cr.demo(), {"practice": 1})
    packet["items"][0]["question"] = "</script><script>alert(123)</script>"
    html = cr.render(packet)
    assert "</script><script>alert" not in html
    assert set(packet["items"][0]) == {"id", "question", "clock", "schema", "A", "B"}
    assert "reference" not in json.dumps(packet) and "practice" not in json.dumps(
        packet
    )
    assert list(key.values())[0]["reference"] == "B"


def test_counterbalanced_offline_forms(tmp_path, monkeypatch):
    monkeypatch.setattr(cr, "ROOT", tmp_path)
    with pytest.raises(ValueError):
        cr.private_dir(tmp_path / "public")
    out = tmp_path / "runs" / "pilot"
    cases = {str(i): cr.demo()["practice"] for i in range(66)}
    key = cr.issue(out, cases, ["R1", "R2"])
    with pytest.raises(FileExistsError):
        cr.issue(out, cases, ["R1", "R2"])
    a, b = key["packets"].values()
    assert not set(a) & set(b)
    sides = {r["case"]: r["reference"] for r in a.values()}
    assert Counter(sides.values()) == {"A": 33, "B": 33}
    assert all(sides[r["case"]] != r["reference"] for r in b.values())
    for role, entry in key["files"].items():
        with ZipFile(out / f"{role}.zip") as z:
            assert set(z.namelist()) == {
                "avaliacao.html",
                "treino.html",
                "instrucoes.txt",
            }
            assert z.read("avaliacao.html") == (out / f"{role}.html").read_bytes()
        data = (
            (out / (role + ".html"))
            .read_text()
            .split('type="application/json">')[1]
            .split("</script>")[0]
        )
        packet = json.loads(data)
        mapping = key["packets"][entry["packet"]]
        for x in packet["items"]:
            assert x[mapping[x["id"]]["reference"]] == cr.demo()["practice"]["pair"][0]


def ballot(side, ref="yes", pred="no", exposure="no"):
    mapping = {"test": dict(case="q", reference=side, group="mock")}
    ans = dict(
        revealed=True,
        clarity="clear",
        axis="value",
        effect="different",
        intent="Population and time",
        reason="Comparison of SQL statements",
        confidence="medium",
        exposure=exposure,
    )
    ans["A"], ans["B"] = (ref, pred) if side == "A" else (pred, ref)
    doc = dict(version=cr.VERSION, kind="final", packet="id", answers={"test": ans})
    return doc, mapping


def oriented(*args, **kwargs):
    doc, mapping = ballot(*args, **kwargs)
    return ca.validate(doc, "id", mapping)


def test_alignment_and_unresolved_votes():
    a = oriented("A")
    b = oriented("B")
    assert ca.compare(a, b)["primary"]["matches"] == 1
    assert ca.compare(a, b)["pending"] == {}
    assert ca.resolve({"R1": a, "R2": b}, {}) == {"q": "reference_only"}
    b = oriented("B", "no", "yes")
    assert "q" in ca.compare(a, b)["pending"]
    with pytest.raises(ValueError):
        ca.resolve({"R1": a, "R2": b}, {})
    assert ca.resolve({"R1": a, "R2": b}, oriented("B"))["q"] == "reference_only"
    assert (
        ca.resolve({"R1": a, "R2": b}, oriented("A", "unknown"))["q"] == "no_consensus"
    )
    b = oriented("B", exposure="yes")
    assert ca.compare(a, b)["without_exposure"]["n"] == 0
    assert (
        ca.resolve({"R1": a, "R2": b}, oriented("A", "no", "yes"))["q"]
        == "no_consensus"
    )


def test_agreement_and_invalid_returns():
    assert ca.agreement([("a", "a"), ("b", "b"), ("a", "b"), ("b", "a")])["kappa"] == 0
    assert ca.agreement([("a", "a")])["kappa"] is None
    doc, mapping = ballot("A")
    for change in [dict(packet="different"), dict(kind="progress"), dict(answers={})]:
        with pytest.raises(ValueError):
            ca.validate(doc | change, "id", mapping)
    for change in [dict(revealed=False), dict(confidence="oops"), dict(reason="")]:
        with pytest.raises(ValueError):
            ca.validate(
                doc | {"answers": {"test": doc["answers"]["test"] | change}},
                "id",
                mapping,
            )
