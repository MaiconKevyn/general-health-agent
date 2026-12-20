"""C.3 combines the unchanged projection and ranking blocks in one request."""

from functools import partial

from .output import INSTRUCTIONS as BASE
from .projection import PROJECTION
from .ranking import RANKING
from .sql_only import generate_sql

INSTRUCTIONS = BASE + PROJECTION + RANKING
predict = partial(generate_sql, instructions=INSTRUCTIONS)
