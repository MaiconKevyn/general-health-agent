import json
import re

import pytest

from research import tracking as t, tracking_local as local


def test_public_index_current_and_links_resolve():
    studies = t.register()
    built = t.build(studies)
    for name, content in built.items():
        assert (t.BASE / name).read_text() == content
        assert "/Users/" not in content
    report = built["README.md"]
    for s in studies:
        assert f"({s['estudo']}/README.md)" in report
    for link in re.findall(r"\]\(([^)]+)\)", report):
        if not link.startswith("https://"):
            assert (t.BASE / link.split("#")[0]).is_file(), link


def test_scopes_and_sources():
    data = t.read(t.BASE / "resultados.csv")
    key = {(r["fonte"], r["linha"]) for r in data}
    assert len(key) == len(data)
    sample = [r for r in data if r["grupo"] == t.SAMPLES and r["variante"] == "H.19"]
    assert {r["conjunto"] for r in sample} == set(t.DATASETS)
    assert sum(int(r["acertos"]) for r in sample) == 353
    assert sum(int(r["respondiveis"]) for r in sample) == 514
    assert sum(int(r["irrespondiveis"]) for r in sample) == 86
    assert {
        (r["modo"], r["acertos"])
        for r in data
        if r["estudo"] == "2026-12-20-sihrd9" and r["variante"] == "D.1"
    } == {("inicial", "246"), ("séries", "252")}
    for row in data:
        path = t.ROOT / row["fonte"]
        assert t.checksum(path) == row["sha256"]
        if row["casos"]:
            assert (t.ROOT / row["casos"]).is_file()
        assert row["modelo"] in {"Mini", "Qwen", "Luna"}
        assert row["pasta_estudo"].startswith("runs/")
        assert row["acertos"] or row["estudo"] == "2026-12-20-cm"


def test_detect_unregistered_study(tmp_path):
    (tmp_path / "registro.csv").write_text("estudo\n")
    (tmp_path / "2027-01-01-new").mkdir()
    with pytest.raises(ValueError, match="unregistered"):
        t.register(tmp_path)


def test_local_tamper_detected(tmp_path):
    example = tmp_path / "response.json"
    example.write_text("{}")
    m = tmp_path / "manifest.json"
    m.write_text(json.dumps({example.name: t.checksum(example)}))
    assert local.manifest(tmp_path, "manifest", 1, t.checksum(m)) == 1
    example.write_text("null")
    with pytest.raises(ValueError, match="mismatch"):
        local.manifest(tmp_path, "manifest", 1)
    with pytest.raises(ValueError, match="incomplete"):
        local.manifest(tmp_path, "manifest", 2)


def test_local_navigation_and_missing_files(tmp_path, monkeypatch):
    monkeypatch.setattr(local, "RUNS", tmp_path)
    study = dict(
        estudo="example",
        titulo="Test",
        grupo="Análises e preparação",
        pastas_locais="robustness-example",
    )
    with pytest.raises(SystemExit, match="missing"):
        local.audit([study])
    folder = tmp_path / "robustness-example"
    folder.mkdir()
    (folder / "robustez.html").write_text("private content")
    for i in range(27):
        (folder / f"result-{i}.json").write_text("{}")
    local.audit([study])
    report = (tmp_path / "indice-experimentos.md").read_text()
    assert "robustness-example/robustez.html" in report
    assert "private content" not in report
