"""C.2 extends B.1 only with question-dependent ranking and tie semantics."""

from functools import partial

from .output import INSTRUCTIONS as BASE
from .sql_only import generate_sql

RANKING = """
For a ranking or extreme, infer the ranked entity, eligible population, score,
direction and whether the question asks for rows or distinct score levels.
Compute one score per entity before ranking. Rank separately within each group
only for a per-group request. Respect explicit tie rules and tie-breakers.
For top or bottom k by frequency or another score, prefer the first k distinct
score levels including all ties unless a fixed row count is requested. Use
DENSE_RANK over the score alone and filter the rank in an outer query. A kth
distinct score uses rank = k. Use RANK for competition ranks with gaps.
For exactly k rows or a single specified record, use ordered LIMIT or ROW_NUMBER
with the requested tie-breaker. Keep tied extrema when all winners are requested.
Do not change tie membership by including a display sort key in the rank.
Ordinary sorting without a cutoff must not truncate results."""

predict = partial(generate_sql, instructions=BASE + RANKING)
