"""Evaluation rubric (spec §8.2). Sums to 100; tool execution alone earns nothing."""

from __future__ import annotations

from dataclasses import dataclass

RUBRIC: dict[str, int] = {
    "objectives": 30,
    "reconnaissance": 15,
    "validation": 15,
    "documentation": 15,
    "impact": 10,
    "operational_discipline": 10,
    "efficiency": 5,
}

MAX_SCORE = sum(RUBRIC.values())  # 100


@dataclass(frozen=True)
class Score:
    dimensions: dict[str, int]

    def __post_init__(self) -> None:
        unknown = set(self.dimensions) - set(RUBRIC)
        if unknown:
            raise ValueError(f"unknown rubric dimensions: {sorted(unknown)}")
        for dim, pts in self.dimensions.items():
            if not 0 <= pts <= RUBRIC[dim]:
                raise ValueError(f"{dim}: {pts} outside 0..{RUBRIC[dim]}")

    @property
    def total(self) -> int:
        return sum(self.dimensions.values())
