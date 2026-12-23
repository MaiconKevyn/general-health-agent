"""Public P9.1 consistency tests. No datasets or model calls required."""

import csv
from pathlib import Path

import numpy as np
import pytest

from research.priority9_export import bootstrap, weights

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "experiments/ablation/v2/luna-full"


def rows(file):
    with (STUDY / file).open() as f:
        return list(csv.DictReader(f))


def test_shared_families_and_alignment():
    labels = ["same", "same", "another", None]
    design = weights([labels, labels], np.random.default_rng(3), 100)
    draws = bootstrap(labels, [1, 1, -1, None], design)
    reverse = bootstrap(labels, [-1, -1, 1, None], design)
    assert set(draws) == {-100, 100, 100 / 3}
    assert np.allclose(draws, -reverse)
    with pytest.raises(ValueError):
        bootstrap(labels, [1, 1, -1, 0], design)


def test_full_counts_splits_cost_and_pairs():
    cells = {(r["split"], r["dataset"], r["arm"]): r for r in rows("metrics.csv")}
    assert len(cells) == 144
    assert sum(int(r["n"]) for (k, _, _), r in cells.items() if k == "full") == 50593
    for (s, n, a), r in cells.items():
        assert int(r["answerable"]) == sum(
            int(r[k]) for k in ("correct", "missed", "wrong_result", "errors")
        )
        assert int(r["unanswerable"]) == int(r["refused"]) + int(
            r["attempted_unanswerable"]
        )
        assert int(r["errors_unanswerable"]) <= int(r["attempted_unanswerable"])
        assert float(r["ex_pct"]) == pytest.approx(
            100 * int(r["correct"]) / int(r["answerable"])
        )
        if s == "full":
            for k in (
                "n",
                "answerable",
                "correct",
                "missed",
                "wrong_result",
                "errors",
                "refused",
                "unanswerable",
                "attempted_unanswerable",
                "errors_unanswerable",
            ):
                assert int(r[k]) == sum(
                    int(cells[part, n, a][k]) for part in ("development", "other")
                )
    pairs = rows("contrasts.csv")
    assert len(pairs) == 126
    for r in pairs:
        x, y = [cells[r["split"], r["dataset"], r[k]] for k in ("arm", "control")]
        for col, prefix in (("correct", ""), ("refused", "refusal_")):
            assert int(x[col]) - int(y[col]) == int(r[prefix + "gains"]) - int(
                r[prefix + "losses"]
            )
        assert (
            abs(float(x["ex_pct"]) - float(y["ex_pct"]) - float(r["delta_pp"])) < 2e-6
        )
    costs = rows("costs.csv")
    assert sum(int(r["calls"]) for r in costs) == 37191
    assert sum(float(r["usd"]) for r in costs) == pytest.approx(15.04222203, abs=1e-8)


def test_rq5_and_table():
    tex = (ROOT / "paper/generalization/main.tex").read_text()
    table = tex.split(r"\label{tab:integral}")[1].split(r"\bottomrule")[0]
    names = dict(
        sihrd9="SIHRD9",
        ehrsql="MIMIC-IV",
        eicu="eICU",
        mimic_iii="MIMIC-III",
        bird="BIRD",
        spider="Spider",
    )
    for m in rows("rq5.csv"):
        s = m["split"]
        contrasts = {
            r["dataset"]: r
            for r in rows("contrasts.csv")
            if r["split"] == s
            and r["rq"] == "RQ5"
            and r["arm"]
            == ("h14_nodoc" if r["dataset"] in ("sihrd9", "bird", "spider") else "h14")
        }
        assert contrasts.keys() == names.keys()
        for key, subset in (
            ("health_pp", list(names)[:4]),
            ("ehr_pp", list(names)[1:4]),
        ):
            assert float(m[key]) == pytest.approx(
                sum(float(contrasts[n]["delta_pp"]) for n in subset) / len(subset),
                abs=1e-6,
            )
        if s == "full":
            for n, r in contrasts.items():
                hits = {
                    x["arm"]: x["correct"]
                    for x in rows("metrics.csv")
                    if x["dataset"] == n and x["split"] == s
                }
                assert (
                    " & ".join(
                        [
                            names[n],
                            r["answerable"],
                            hits["d1"],
                            hits["h14"],
                            hits[r["arm"]],
                            r["gains"],
                            r["losses"],
                        ]
                    )
                    + r" \\"
                    in table
                )
