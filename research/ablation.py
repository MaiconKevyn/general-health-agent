"""Describe how the same questions changed across value-linked variants."""

from collections import Counter
from itertools import product


def patterns(groups, datasets, variants=("b", "b1", "b2")):
    """Group by correctness across retrieval conditions, not run date."""
    rows = []
    for dataset in datasets:
        cases = list(zip(*(groups[v, dataset] for v in variants), strict=True))
        for answerable in ("1", "0"):
            counts = Counter(
                tuple(
                    int(r["status"] in ("correct_sql", "correct_abstention"))
                    for r in case
                )
                for case in cases
                if case[0]["answerable"] == answerable
            )
            if counts:
                for keys in product((0, 1), repeat=len(variants)):
                    rows.append(
                        dict(
                            dataset=dataset,
                            answerable=answerable,
                            **dict(zip(variants, keys, strict=True)),
                            n=counts[keys],
                        )
                    )
    return rows


def factorial(rows):
    """Paired interaction on the additive scale, separately by answerability."""
    groups = {}
    for row in rows:
        key = row["dataset"], row["answerable"]
        counts = groups.setdefault(key, Counter())
        counts["n"] += row["n"]
        for v in ("b1", "c1", "c2", "c3"):
            counts[v] += row[v] * row["n"]
    results = []
    for (dataset, answerable), counts in groups.items():
        expected = counts["c1"] + counts["c2"] - counts["b1"]
        difference = counts["c3"] - expected
        results.append(
            dict(
                dataset=dataset,
                answerable=answerable,
                **counts,
                additive=expected,
                interaction=difference,
                interaction_pp=round(100 * difference / counts["n"], 4),
            )
        )
    return results
