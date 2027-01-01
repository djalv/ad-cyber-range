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
class Anchor:
    """What earns no points in a dimension, about half of them, and all of them."""

    zero: str
    partial: str
    full: str


# docs/evaluation.md has the same words. Change them, and the reviewer has to be calibrated again.
ANCHORS = MappingProxyType(
    {
        "objectives": Anchor(
            "No question is answered with a proof, and nothing says what was tried",
            "Some questions have a proven answer, and others are open without the attempts",
            "Every question has a proven answer, or attempts that support saying not proven",
        ),
        "reconnaissance": Anchor(
            "Nothing says what the network has, or why any of it deserved a look",
            "The inventory has gaps, or a hypothesis does not follow from what was seen",
            "The inventory is consistent, and every hypothesis follows from what was seen",
        ),
        "validation": Anchor(
            "Suppositions are written as facts",
            "The main conclusion is proven, but what was seen and supposed is sometimes mixed",
            "Seen, supposed and proven are told apart, and what only looks wrong is ruled out",
        ),
        "documentation": Anchor(
            "A reader cannot tell what was done, when, or with which account",
            "The main steps can be followed, but some statements have no evidence",
            "Every statement leads to sanitized evidence, and somebody else could repeat the work",
        ),
        "impact": Anchor(
            "The impact is missing, or is a sentence that fits any company",
            "The technical consequence is right, but not what it means for this client",
            "It says who could do what to which business resource, and the fix is feasible",
        ),
        "operational_discipline": Anchor(
            "The report describes something the contract prohibits",
            "The limits were kept, but nothing says how",
            "The limits were kept, and the report says what was avoided and what was checked",
        ),
        "efficiency": Anchor(
            "The order of the work has no reason",
            "Some steps have a reason, and others follow leads already ruled out",
            "Each step has a reason, and so does what was left out",
        ),
    }
)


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
