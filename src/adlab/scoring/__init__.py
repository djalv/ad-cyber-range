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
