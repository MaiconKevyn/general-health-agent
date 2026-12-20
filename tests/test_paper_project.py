"""Scientific claims and consistency of the Solaris / BibTeX handoff."""

import csv
import re
from pathlib import Path

from paper.build import BEGIN, END, embed

ROOT = Path(__file__).resolve().parents[1]
TEX = (ROOT / "paper/main.tex").read_text()
BIB = (ROOT / "paper/references.bib").read_text()


def test_external_database_and_solaris_match_all_citations():
    main, preview = TEX.split(BEGIN)
    preview, _ = preview.split(END)
    assert r"\bibliographystyle{IEEEtran}" in main
    assert r"\bibliography{references}" in main
    assert r"\IfFileExists{references.bib}" in main
    assert r"\bstctlcite{ieeecontrol}" in main
    assert embed(TEX, preview) == TEX
    keys = re.findall(r"^@(?!IEEEtranBSTCTL)\w+\{([^,]+),", BIB, re.M)
    assert len(keys) == len(set(keys))
    cited = re.findall(r"\\cite\{([^}]+)\}", main)
    order = list(dict.fromkeys(key for group in cited for key in group.split(",")))
    assert set(keys) == set(order)
    assert re.findall(r"\\bibitem\{([^}]+)\}", preview) == order
    for entry in re.split(r"^@(?:misc|inproceedings|article)\{", BIB, flags=re.M)[1:]:
        assert all(f"{k} = " in entry for k in ("title", "author", "year"))
        assert "doi = {10." in entry or "url = {https://" in entry


def test_planning_contrast_uses_direct_control():
    split = {}
    for study in ("d1", "transfer"):
        path = ROOT / f"experiments/2026-12-19-{study}/metrics.csv"
        with path.open() as stream:
            for r in csv.DictReader(stream):
                if r["dataset"] in ("ehrsql", "mimic_iii", "eicu") and r["variant"] in (
                    "b1",
                    "b2",
                ):
                    split[r["dataset"], r["variant"]] = r
    assert len(split) == 6

    def delta(db, key):
        return int(split[db, "b2"][key]) - int(split[db, "b1"][key])

    cohorts = ("ehrsql", "eicu", "mimic_iii")
    refuses = sum(delta(db, "correct_abstention") for db in cohorts)
    missed = sum(delta(db, "missed") for db in cohorts)
    assert f"{refuses} more correct refusals but {missed} more missed answers" in TEX
    assert all(
        delta(db, "correct_abstention") > 0 and delta(db, "missed") > 0
        for db in cohorts
    )
    assert (
        f"{delta('eicu', 'correct_abstention')} correct refusals on eICU and {delta('mimic_iii', 'correct_abstention')} on MIMIC-III"
        in TEX
    )
