"""RQ1. Instructions about the entity, the visible columns and ranking ties."""

ENTITY = """
Identify the entity being counted and what one output row represents. Specify the
aggregation, filters, grouping keys and any ranking requested. Distinguish entities
from events and avoid multiplying them through joins. In the final SELECT list only
the requested answers in order. Keys used only to group, sort or filter, auxiliary
counts, identifiers and units are not output columns unless requested. Preserve
multiple columns when requested. For yes/no questions use a SQLite boolean unless
a different representation is requested."""


# One additional instruction block. No schema names, label access or row rewriting.
PROJECTION = """
Determine the final projection from this question before writing SQL.
Map each requested answer to an expression in the outer SELECT, in request order.
Separate what to return from how to compute it:
- For a list of entities identified by a criterion, return the requested entity
  attributes alone. A frequency, score or position used to choose them stays
  internal unless the question also asks for it.
- For a sequence of measurements over intervals, return the requested measure
  alone when time only defines the intervals. Return time too if requested.
- For a labeled breakdown or a request to identify each group with its measures,
  include the group labels and all requested measures. Keep multiple attributes
  and side-by-side comparisons when requested.
Check that every visible expression answers a part of the question and every
requested part is present. Keep helper expressions inside the query."""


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


INSTRUCTIONS = ENTITY + PROJECTION + RANKING
