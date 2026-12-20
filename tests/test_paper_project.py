"""Scientific claims and consistency of the Solaris / BibTeX handoff."""

import csv
import re
from pathlib import Path

import pytest

from paper.build import check_references

ROOT = Path(__file__).resolve().parents[1]
TEX = (ROOT / "paper/main.tex").read_text()
BIB = (ROOT / "paper/references.bib").read_text()


def test_external_bibtex_is_the_only_source_for_all_citations():
    assert r"\bibliographystyle{IEEEtran}" in TEX
    assert TEX.count(r"\bibliography{references}") == 1
    assert r"\bstctlcite{ieeecontrol}" in TEX
    assert r"\begin{thebibliography}" not in TEX
    assert r"\bibitem" not in TEX
    assert not re.search(r"\\begin\{filecontents\*?\}.*\{references\.bib\}", TEX)
    keys = re.findall(r"^@(?!IEEEtranBSTCTL)\w+\{([^,]+),", BIB, re.M)
    assert len(keys) == len(set(keys))
    cited = re.findall(r"\\cite\{([^}]+)\}", TEX)
    assert set(keys) == {key for group in cited for key in group.split(",")}
    for entry in re.split(r"^@(?:misc|inproceedings|article)\{", BIB, flags=re.M)[1:]:
        assert all(f"{k} = " in entry for k in ("title", "author", "year"))
        assert "doi = {10." in entry or "url = {https://" in entry


def test_generated_bibliography_follows_first_citation_order():
    aux = r"\citation{ieeecontrol}\citation{a,b}\citation{a}"
    assert check_references(aux, r"\bibitem{a}\bibitem{b}") == 2
    for invalid in ("", r"\bibitem{a}", r"\bibitem{b}\bibitem{a}"):
        with pytest.raises(ValueError, match="citation order"):
            check_references(aux, invalid)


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
