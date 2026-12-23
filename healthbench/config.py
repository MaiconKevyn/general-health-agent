"""Which components are on. A named preset is data, never another code path."""

from dataclasses import dataclass, replace

SOURCES = ("none", "induced", "external", "both")


@dataclass(frozen=True)
class Config:
    values: bool = True
    output_rules: bool = True
    spelling: bool = True
    descriptions: str = "induced"
    retrieval: str = "catalog"
    repair: bool = False
    compiler: bool = False
    focus: bool = False
    confidence: bool = False

    def __post_init__(self):
        if sum((self.repair, self.compiler, self.focus, self.confidence)) > 1:
            raise ValueError("Test each intervention separately")
        if self.descriptions not in SOURCES or self.retrieval not in (
            "simple",
            "catalog",
        ):
            raise ValueError("Unknown configuration")
        if self.descriptions == "both" and self.retrieval == "simple":
            raise ValueError("Only the catalog combines both sources")

    @property
    def induced(self):
        return self.descriptions in ("induced", "both")

    @property
    def external(self):
        return self.descriptions in ("external", "both")


CANDIDATE = Config()
_A = Config(
    values=False,
    output_rules=False,
    spelling=False,
    descriptions="none",
    retrieval="simple",
)
_C3 = replace(_A, values=True, output_rules=True)
_D1 = replace(_C3, spelling=True)

# Names used in the paper and in earlier studies.
PRESETS = {
    "a": _A,
    "b": replace(_A, values=True),
    "c3": _C3,
    "d1": _D1,
    "g1": replace(_D1, compiler=True),
    "h7": replace(_D1, descriptions="external"),
    "h8": replace(_D1, descriptions="induced"),
    "h10_nodoc": CANDIDATE,
    "h10": replace(CANDIDATE, descriptions="both"),
    # Remove one component at a time.
    "cpt_ni": replace(CANDIDATE, descriptions="external"),
    "cpt_none": replace(CANDIDATE, descriptions="none"),
    "cpt_noval": replace(CANDIDATE, values=False),
    "cpt_noground": replace(CANDIDATE, spelling=False),
    "repair": replace(CANDIDATE, repair=True),
    # Selected components together. The measured "repair" arm used H.10.
    "selected-draft": replace(_D1, values=False),
    "selected-v1": replace(_D1, values=False, repair=True),
    "focus-v1": replace(CANDIDATE, focus=True),
    "confidence-v1": replace(CANDIDATE, confidence=True),
}


# Calibration and independent draws must be supplied through the Python API.
RUNNABLE = tuple(k for k, preset in PRESETS.items() if not preset.confidence)


# Pair selectors need two pre-existing candidates and a shared investigation plan.
# They are not single-question generation presets.
PAIR_SELECTORS = {"investigation-control": False, "investigation-v1": True}
