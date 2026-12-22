import json
from collections import Counter
from unittest.mock import Mock

import pytest

from healthbench import combined, output, projection, ranking
from research import ablation_plan as plan
from research.ablation_population import full_order


def test_frozen_matrix_and_totals():
    rows = plan.verify()
    assert len(rows) == len({(r["version"], r["dataset"]) for r in rows}) == 234
    assert len({r["definition"] for r in rows}) == 39
    assert Counter(r["version"] for r in rows) == {k + "@1": 6 for k in plan.ARMS}
    assert sum(bool(r["historical_luna"]) for r in rows) == 53
    assert all(
        bool(r["historical_luna"]) == (r["condition"] == "protocolo integral histórico")
        for r in rows
    )
    inventory = json.loads((plan.SPEC / "population.json").read_text())
    for key, total in dict(
        n=6675, answerable=5267, databases=35, development=600
    ).items():
        assert sum(d[key] for d in inventory.values()) == total
    for d in inventory.values():
        assert set(d) == {
            "n",
            "answerable",
            "databases",
            "development",
            "database_hashes",
            "source",
            "evaluation",
            "audit",
        }
        assert len(d["database_hashes"]) == d["databases"]


def test_controls_and_shared_predictions():
    for row in plan.verify():
        dataset = row["dataset"]
        arm = row["version"].split("@")[0]
        if arm == "h1":
            assert row["control"] == ("f6" if dataset == "sihrd9" else "f3")
        if arm == "f6" and dataset != "sihrd9":
            assert row["condition"] == "sem dicionário F.6"
        if arm == "h7" and dataset in plan.CLINICAL:
            assert row["condition"] == "repetição de D.1"
        if arm == "h4" and dataset == "sihrd9":
            assert row["condition"] == "repetição de E.1"
        if arm in {"h11", "h12", "h13", "h14"}:
            assert row["reuse"] == "h10.raw"
        if arm in {"h15", "h18", "h19"}:
            assert (row["control"], row["reuse"]) == ("h14", "h14.final")
        if arm == "d1":
            assert row["reuse"] == "c3.raw"


def test_projection_and_ranking_factorial():
    def request(module):
        client = Mock()
        send = client.chat.completions.create
        send.side_effect = RuntimeError("intercept")
        with pytest.raises(RuntimeError, match="intercept"):
            module.predict(client, "mock", "CREATE TABLE t (x int)", "Count rows")
        send.assert_called_once()
        return send.call_args.kwargs

    baseline = request(output)
    instruction = baseline["messages"][0]["content"]
    for module, addition in [
        (projection, projection.PROJECTION),
        (ranking, ranking.RANKING),
        (combined, projection.PROJECTION + ranking.RANKING),
    ]:
        actual = request(module)
        baseline["messages"][0]["content"] = instruction + addition
        assert actual == baseline


@pytest.mark.parametrize(
    "change",
    [
        {"controle": "h19"},
        {"reuso": "h14.raw"},
        {"id": "h18"},
        {"min": "2"},
        {"hipotese": ""},
    ],
)
def test_invalid_definition(change):
    variants = plan.read(plan.SPEC / "variants.csv")
    variants[-1].update(change)
    with pytest.raises(ValueError):
        plan.validate(variants)


def test_alignment_and_inventory_drift(tmp_path):
    order = full_order(102, list(range(1, 101)))
    assert order == [False] + [True] * 100 + [False]
    for bad in [
        list(range(99)),
        list(range(100)) + [0],
        list(range(99)) + [0],
        list(range(99)) + [102],
    ]:
        with pytest.raises(ValueError):
            full_order(102, bad)
    local = tmp_path / "example" / "evaluation.json"
    local.parent.mkdir()
    local.write_text(json.dumps(dict(keys=list(range(102)), development=order)))
    expected = {"example": dict(n=102, evaluation=plan.checksum(local))}
    path = tmp_path / "inventory.json"
    path.write_text(json.dumps(expected))
    plan.verify_inventory(path, expected)
    local.write_text(
        json.dumps(dict(keys=list(reversed(range(102))), development=order))
    )
    with pytest.raises(ValueError, match="alignment"):
        plan.verify_inventory(path, expected)
    path.write_text("{}")
    with pytest.raises(ValueError, match="inventory"):
        plan.verify_inventory(path, expected)


def test_new_studies_do_not_rewrite_v1(monkeypatch):
    original = plan.read

    def future(path):
        records = original(path)
        if path.name == "resultados.csv":
            records.insert(0, dict(records[0], estudo="future", fonte="future.csv"))
        if path.name == "registro.csv":
            records.insert(0, dict(records[0], estudo="future"))
        return records

    monkeypatch.setattr(plan, "read", future)
    plan.verify()
