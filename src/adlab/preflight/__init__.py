"""Preflight: non-mutating checks returning PASS / WARN / FAIL / UNKNOWN (spec §14.5).

Preflight runs before any change and is repeatable after relevant changes. UNKNOWN on a
mandatory safety check blocks release, exactly like FAIL. An AI response can never
reclassify a severity decided by the engine.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable


class Verdict(str, Enum):
    """Outcome of one check."""

    PASS = "PASS"  # noqa: S105  # verdict label, not a credential
    WARN = "WARN"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"


# UNKNOWN blocks like FAIL: missing information is never an implied authorization (spec §13.6).
BLOCKING: frozenset[Verdict] = frozenset({Verdict.FAIL, Verdict.UNKNOWN})


@dataclass(frozen=True)
class Check:
    """Result of one preflight check.

    Attributes:
        name: Stable identifier of the check.
        verdict: Outcome of the check.
        detail: Sanitized explanation; never contains secrets.
        mandatory: Whether a blocking verdict prevents release.
        fix: Where to start when something is wrong.
    """

    name: str
    verdict: Verdict
    detail: str
    mandatory: bool = True
    fix: str = ""

    @property
    def blocks_release(self) -> bool:
        """Whether this result alone prevents releasing a run."""
        return self.mandatory and self.verdict in BLOCKING


def release_blocked(checks: Iterable[Check]) -> bool:
    """Tell whether a set of checks prevents releasing a run.

    Args:
        checks: Results to evaluate.

    Returns:
        True if any mandatory check is FAIL or UNKNOWN.
    """
    return any(check.blocks_release for check in checks)
