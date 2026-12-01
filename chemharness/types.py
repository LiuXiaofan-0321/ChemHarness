"""Core data types shared by every layer of the harness.

The harness reasons about *experiments*, not about text. Every object below is a typed view of
an experimental design or of a measured outcome, and every decision carries a provenance record
that says which source of information produced it (design structure, measured data, LLM prior,
or LLM fallback). This is what makes the harness auditable: for any choice it can answer
"was this the model's guess or something we measured?".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Source(str, Enum):
    """Where the information behind a decision came from."""

    DESIGN = "design"          # structure of the experimental design (e.g. the design centre)
    DATA = "data"              # measured outcomes (precedent rows, own campaign, past campaigns)
    STRUCTURE = "structure"    # an LLM- or data-derived statement about *which* data are relevant
    LLM_PRIOR = "llm_prior"    # the language model's own value judgement
    RANDOM = "random"          # exploration / tie-breaking


Level = frozenset  # a resolved factor level: set of identity keys (InChIKey block, parsed number, "<absent>")


@dataclass(frozen=True)
class Condition:
    """One point of the condition space: a resolved level for every varying factor."""

    levels: tuple[tuple[str, Level], ...]          # ((factor, level), ...) in factor order

    def __getitem__(self, factor: str) -> Level:
        for f, lv in self.levels:
            if f == factor:
                return lv
        raise KeyError(factor)

    @property
    def factors(self) -> tuple[str, ...]:
        return tuple(f for f, _ in self.levels)

    def distance(self, other: "Condition") -> int:
        """Number of factors on which two conditions differ (Hamming distance on the design)."""
        return sum(self[f] != other[f] for f in self.factors)


@dataclass
class Observation:
    """A measured outcome. Only observations are ever written to experimental memory."""

    condition: Condition
    value: float                     # outcome on the task's scale (yield, or yield x selectivity)
    campaign: str = ""               # which campaign / screening table it belongs to
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass
class Design:
    """A compiled screening problem: candidate conditions plus whatever has already been measured."""

    factors: tuple[str, ...]
    candidates: list[Condition]
    observed: list[Observation] = field(default_factory=list)
    campaign: str = ""
    kind: str = "static"             # "single" / "all" (RxnOptBench) or "campaign" (sequential HTE)

    @property
    def n(self) -> int:
        return len(self.candidates)


@dataclass
class Provenance:
    """Why the harness chose what it chose."""

    source: Source
    rule: str                        # e.g. "level_transfer", "design_centre", "llm_fallback"
    confidence: float | None = None  # agreement-based confidence in [0, 1] when available
    notes: dict[str, Any] = field(default_factory=dict)


@dataclass
class Decision:
    choice: int                      # index into Design.candidates
    provenance: Provenance
    scores: list[float] | None = None
