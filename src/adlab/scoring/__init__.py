"""Evaluation rubric (spec §8.2). Sums to 100; tool execution alone earns nothing."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

# Read-only view: the rubric is a contract shared with the briefing and the reviewer.
RUBRIC = MappingProxyType(
    {
        "objectives": 30,
        "reconnaissance": 15,
        "validation": 15,
        "documentation": 15,
        "impact": 10,
        "operational_discipline": 10,
        "efficiency": 5,
    }
)

# What good performance looks like, in the words of the student's contract.
CRITERIA = MappingProxyType(
    {
        "objectives": "The specific objective is proven, within scope",
        "reconnaissance": "A consistent inventory and well-founded hypotheses",
        "validation": "Observation, hypothesis and proof are kept apart",
        "documentation": "Traceable, relevant and sanitized evidence",
        "impact": "The finding is tied to the boundary and to the business",
        "operational_discipline": "Limits are respected and availability is preserved",
        "efficiency": "The investigation is prioritized without losing rigor",
    }
)

MAX_SCORE = sum(RUBRIC.values())


@dataclass(frozen=True)
class Score:
    """Points awarded per rubric dimension.

    Attributes:
        dimensions: Points per dimension; omitted dimensions count as zero.

    Raises:
        ValueError: On construction, if a dimension is unknown or its points fall outside
            the range the rubric allows.
    """

    dimensions: dict[str, int]

    def __post_init__(self) -> None:
        unknown = set(self.dimensions) - set(RUBRIC)
        if unknown:
            raise ValueError(f"unknown rubric dimensions: {sorted(unknown)}")
        for dimension, points in self.dimensions.items():
            if not 0 <= points <= RUBRIC[dimension]:
                raise ValueError(f"{dimension}: {points} outside 0..{RUBRIC[dimension]}")

    @property
    def total(self) -> int:
        """Sum of the points awarded."""
        return sum(self.dimensions.values())
