"""Pair public D.1, H.8 and document-free H.10 outcomes on the fixed sample."""

import argparse
from statistics import mean

from .component_ablation import HITS, STUDY, csv_bytes, sample, sources

HEALTH = ("sihrd9", *sources.EHR)
ORDER = (*HEALTH, "spider", "bird")
REPORT = STUDY / "catalog.csv"


def compare(data):
    for name in ORDER:
        items = data[name]
        a = [r for r in items if r["answerable"] == "1"]
        u = [r for r in items if r["answerable"] == "0"]
        arm = "h10_nodoc" if name in sources.DOCS else "h10"
        for treatment, base in ((arm, "d1"), (arm, "h8"), ("h8", "d1")):
            if any(not r.get(k) for k in (treatment, base) for r in items):
                raise ValueError(f"Missing outcome in {name}")
            pair = sources.contrast(name, a, u, treatment, base)
            yield dict(
                dataset=name,
                arm=treatment,
                control=base,
                n=len(a),
                hits=sum(r[treatment] in HITS for r in a),
                control_hits=sum(r[base] in HITS for r in a),
                gains=pair["gains"],
                losses=pair["losses"],
                delta_pp=pair["delta_pp"],
                unanswerable=len(u),
                refusals=sum(r[treatment] in sources.REFUSAL for r in u) if u else "",
                control_refusals=sum(r[base] in sources.REFUSAL for r in u)
                if u
                else "",
                refusal_gains=pair["refusal_gains"] if u else "",
                refusal_losses=pair["refusal_losses"] if u else "",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    result = list(compare(sample()))
    content = csv_bytes(result)
    if parser.parse_args().write:
        REPORT.write_bytes(content)
    if REPORT.read_bytes() != content:
        raise SystemExit("Catalog comparison drift")
    for ref in ("d1", "h8"):
        for group in (HEALTH, sources.EHR):
            subset = [
                r
                for r in result
                if r["dataset"] in group
                and r["control"] == ref
                and r["arm"].startswith("h10")
            ]
            delta = mean(100 * (r["gains"] - r["losses"]) / r["n"] for r in subset)
            print(f"H.10 vs {ref} ({len(group)}): {delta:+.4f} pp")


if __name__ == "__main__":
    main()
