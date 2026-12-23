"""A routing source and a protection switch constitute a policy."""

from ..diagnosis.config import DETECTORS

STRUCTURE, OBSERVED = DETECTORS
POLICIES = {
    "investigation-v3b-structural": (STRUCTURE, True),
    "investigation-v3b-permissive": (OBSERVED, False),
    "investigation-v3b": (OBSERVED, True),
}
