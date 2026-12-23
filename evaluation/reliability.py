"""Fit precision by agreement on a separate split. Keep labels outside the agent."""

from collections import Counter

from healthbench.components.confidence import Calibration


def fit(records, *, evaluation_families, threshold):
    """Each record is (family, initial signal, agreement, accepted by evaluator)."""
    held_out = set(evaluation_families)
    if not held_out:
        raise ValueError("Reserve evaluation families first")
    total, hits = Counter(), Counter()
    for family, signal, key, correct in records:
        if not family or family in held_out or type(correct) is not bool:
            raise ValueError("Invalid or overlapping calibration data")
        if signal == "ok":
            total[key] += 1
            hits[key] += correct
    if not total:
        raise ValueError("No eligible drafts")
    return Calibration(
        tuple((k, hits[k], n) for k, n in sorted(total.items())), threshold
    )


def reliability(outcomes):
    """EHRSQL-style utility. Count a failed attempted query as an incorrect answer."""
    counts = Counter(outcomes)
    if not counts or counts.keys() - {"hit", "refused", "wrong", "attempt", "miss"}:
        raise ValueError("Expected evaluated outcomes")
    correct = counts["hit"] + counts["refused"]
    wrong = counts["wrong"] + counts["attempt"]
    n = counts.total()
    return dict(
        n=n,
        rs10=100 * (correct - 10 * wrong) / n,
        coverage=(counts["hit"] + wrong) / n,
        attempts=counts["attempt"],
        refusals=counts["refused"],
        missed=counts["miss"],
        wrong=counts["wrong"],
        hits=counts["hit"],
    )
