"""Preflight: non-mutating checks returning PASS / WARN / FAIL / UNKNOWN (spec §14.5).

Preflight runs before any change and is repeatable after relevant changes. UNKNOWN on a
mandatory safety check blocks release, exactly like FAIL. An AI response can never
reclassify a severity decided by the engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Verdict(str, Enum):
    PASS = "PASS"
    WARN = "WARN"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


# Verdicts that block release when the check is mandatory.
BLOCKING: frozenset[Verdict] = frozenset({Verdict.FAIL, Verdict.UNKNOWN})


@dataclass(frozen=True)
class Check:
    name: str
    verdict: Verdict
    detail: str
    mandatory: bool = True

    @property
    def blocks_release(self) -> bool:
        return self.mandatory and self.verdict in BLOCKING


def release_blocked(checks: list[Check]) -> bool:
    """A run is blocked if any mandatory check is FAIL/UNKNOWN."""
    return any(c.blocks_release for c in checks)
