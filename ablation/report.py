"""Rebuild every public table from the outcomes. No database, key or network.

`python -m ablation.report` checks the published files. Use --write to update them.
"""

import argparse
from collections import defaultdict
import csv
from io import StringIO
from pathlib import Path
import random

from . import panel

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
HEALTH = ("sihrd9", "ehrsql", "eicu", "mimic_iii")
DATASETS = (*HEALTH, "spider", "bird")
LABELS = dict(
    sihrd9="SIHRD9",
    ehrsql="MIMIC-IV",
    eicu="eICU",
    mimic_iii="MIMIC-III",
    spider="Spider",
    bird="BIRD",
)
EHR = HEALTH[1:]
SCOPES = dict(
    all=DATASETS,
    documented=("sihrd9", "spider", "bird"),
    undocumented=EHR,
    sih=("sihrd9",),
    sqlite=DATASETS[1:],
)
SEED = 20261222
DRAWS = 10000


def read(path):
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def dump(rows):
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


class Run:
    """Outcomes of one collection, indexed by dataset, configuration and question."""

    def __init__(self, name, rows):
        self.name = name
        self.cells = defaultdict(dict)
        self.families = defaultdict(dict)
        for r in rows:
            cell = self.cells[r["dataset"], r["config"]]
            if r["question"] in cell:
                raise ValueError("Duplicate outcome")
            cell[r["question"]] = r
            self.families[r["dataset"]][r["question"]] = r.get("family") or ""

    def resolve(self, dataset, config, partner=None):
        """Find the observed condition that plays a role in one dataset."""
        if config == "c3" and partner == "d1" and self.cells.get((dataset, "c3r")):
            return "c3r"  # D.1 validated this second draw of C.3.
        if dataset in EHR and config.endswith("_nodoc"):
            return config.removesuffix("_nodoc")  # The EHR never had a dictionary.
        return config

    def pair(self, dataset, intervention, control):
        a = self.resolve(dataset, intervention)
        b = self.resolve(dataset, control, intervention)
        new, old = self.cells.get((dataset, a)), self.cells.get((dataset, b))
        if not new or not old:
            return None
        if new.keys() != old.keys():
            raise ValueError(f"Different questions: {dataset} {a} {b}")
        ex, refusals = {}, {}
        for q, r in new.items():
            if r["answerable"] != old[q]["answerable"]:
                raise ValueError("Changed denominator")
            group = ex if r["answerable"] == "1" else refusals
            group[q] = (int(r["correct"]), int(old[q]["correct"]))
        return a, b, ex, refusals

    def blocks(self, dataset, pairs):
        """Net change per question family. A question alone when it has none."""
        totals = defaultdict(lambda: [0, 0])
        for q, (new, old) in pairs.items():
            block = totals[self.families[dataset][q] or f"q{q}"]
            block[0] += new - old
            block[1] += 1
        return [tuple(totals[k]) for k in sorted(totals)]


def tally(pairs, prefix=""):
    items = list(pairs.values())
    if not items:
        return dict.fromkeys(
            (prefix + k for k in ("n", "new", "old", "gains", "losses")), ""
        )
    return {
        prefix + "n": len(items),
        prefix + "new": sum(a for a, _ in items),
        prefix + "old": sum(b for _, b in items),
        prefix + "gains": items.count((1, 0)),
        prefix + "losses": items.count((0, 1)),
    }


def mean_effect(groups, draws=DRAWS):
    """Mean difference in points, equal weight per dataset, resampling families."""

    def effect(blocks):
        return 100 * sum(d for d, _ in blocks) / sum(n for _, n in blocks)

    rng = random.Random(SEED)
    values = sorted(
        sum(effect(rng.choices(b, k=len(b))) for b in groups) / len(groups)
        for _ in range(draws)
    )
    point = sum(map(effect, groups)) / len(groups)
    return point, values[int(0.025 * draws)], values[int(0.975 * draws) - 1]


def contrasts(runs, definitions):
    for run in runs:
        for item in definitions:
            for dataset in SCOPES[item["scope"]]:
                found = run.pair(dataset, item["intervention"], item["control"])
                if not found:
                    continue
                a, b, ex, refusals = found
                row = dict(
                    run=run.name,
                    family=item["family"],
                    rq=item["rq"],
                    dataset=dataset,
                    intervention=item["intervention"],
                    control=item["control"],
                    observed=f"{a}-{b}",
                    **tally(ex),
                )
                row["delta_pp"] = (
                    f"{100 * (row['gains'] - row['losses']) / row['n']:.4f}"
                )
                yield row | tally(refusals, "refusal_")


def effects(runs, definitions):
    """Health mean of each main contrast, over at least two datasets."""
    main = [d for d in definitions if d["family"] != "exploratory"]
    for run in runs:
        # A role may be observed under another name, so compare resolved pairs.
        registered = {
            (d, run.resolve(d, i["intervention"]), i["control"])
            for i in main
            for d in SCOPES[i["scope"]]
        }
        seen = set()
        for item in main:
            key = item["intervention"], item["control"]
            if key in seen:
                continue
            seen.add(key)
            blocks, refusal, names = [], [0, 0], []
            for dataset in HEALTH:
                found = run.pair(dataset, *key)
                if (
                    not found
                    or found[0] == found[1]
                    or (dataset, found[0], key[1]) not in registered
                ):
                    continue
                names.append(dataset)
                blocks.append(run.blocks(dataset, found[2]))
                refusal[0] += sum(a - b for a, b in found[3].values())
                refusal[1] += len(found[3])
            if len(blocks) < 2:
                continue
            point, low, high = mean_effect(blocks)
            yield dict(
                run=run.name,
                rq=item["rq"],
                intervention=key[0],
                control=key[1],
                datasets="+".join(names),
                delta_pp=f"{point:.2f}",
                low=f"{low:.2f}",
                high=f"{high:.2f}",
                refusal_pp=f"{100 * refusal[0] / refusal[1]:.2f}" if refusal[1] else "",
            )


def load():
    return [
        Run(r["run"], read(RESULTS / "outcomes" / f"{r['run']}.csv"))
        for r in read(RESULTS / "runs.csv")
    ]


def build():
    runs = load()
    definitions = read(ROOT / "ablation/contrasts.csv")
    pairs, means = list(contrasts(runs, definitions)), list(effects(runs, definitions))
    yield RESULTS / "contrasts.csv", dump(pairs)
    yield RESULTS / "effects.csv", dump(means)
    page = panel.render(
        read(ROOT / "ablation/components.csv"),
        means,
        pairs,
        read(RESULTS / "runs.csv"),
        LABELS,
    )
    yield ROOT / "docs/painel-agente.html", page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    stale = []
    for path, text in build():
        if write:
            path.write_text(text)
        elif not path.exists() or path.read_text() != text:
            stale.append(str(path.relative_to(ROOT)))
    if stale:
        raise SystemExit("Desatualizado: " + ", ".join(stale))
    print("Tabelas atualizadas" if write else "Tabelas conferidas")


if __name__ == "__main__":
    main()
