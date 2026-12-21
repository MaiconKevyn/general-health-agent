"""Stable development samples. Positions and strata are for evaluators only."""

from collections import Counter
from hashlib import sha256

SEED = "gha-20261221-v1"
CLINICAL = ("answerable", "unanswerable")
QUOTAS = {
    "sihrd9": dict.fromkeys(("facil", "media", "dificil", "muito_dificil"), 25),
    "spider": dict.fromkeys(("easy", "medium", "hard", "extra"), 25),
    "bird": {"simple": 2, "moderate": 6, "challenging": 92},
    "ehrsql": dict(zip(CLINICAL, (80, 20), strict=True)),
    "eicu": dict(zip(CLINICAL, (67, 33), strict=True)),
    "mimic_iii": dict(zip(CLINICAL, (67, 33), strict=True)),
}
SIZES = {
    "sihrd9": (100, 100, 100, 100),
    "spider": (248, 446, 174, 166),
    "bird": (8, 32, 460),
    "ehrsql": (931, 232),
    "eicu": (1204, 588),
    "mimic_iii": (1198, 588),
}


def positions(dataset, labels):
    """Zero-based source offsets in evaluation order, including the SIHRD9 prefix."""
    quotas = QUOTAS[dataset]
    if Counter(labels) != dict(zip(quotas, SIZES[dataset], strict=True)):
        raise ValueError(f"Unexpected strata in {dataset}")
    pools = {k: [i for i, label in enumerate(labels) if label == k] for k in quotas}
    result = []
    if dataset == "sihrd9":
        result = [i for group in zip(*pools.values(), strict=True) for i in group][:50]
    initial = set(result)
    for k, group in pools.items():
        remaining = (i for i in group if i not in initial)
        pools[k] = sorted(
            remaining,
            key=lambda i: sha256(f"{SEED}/{dataset}/{k}/{i}".encode()).digest(),
        )
    counts = Counter(labels[i] for i in result)
    # Resume the four-level interleave at item 51 (hard), without reselecting.
    order = list(quotas)
    offset = len(result) % len(order)
    for k in order:
        pools[k] = pools[k][: quotas[k] - counts[k]]
    result.extend(
        pools[k][j]
        for j in range(max(quotas.values()))
        for k in order[offset:] + order[:offset]
        if j < len(pools[k])
    )
    if len(set(result)) != 100 or Counter(labels[i] for i in result) != quotas:
        raise ValueError("Incomplete sample")
    return result
