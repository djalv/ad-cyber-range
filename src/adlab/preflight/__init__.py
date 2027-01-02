"""Preflight: non-mutating checks returning PASS / WARN / FAIL / UNKNOWN (spec §14.5).

Preflight runs before any change and is repeatable after relevant changes. UNKNOWN on a
mandatory safety check blocks release, exactly like FAIL. An AI response can never
reclassify a severity decided by the engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from adlab.models import Verdict

if TYPE_CHECKING:
    from collections.abc import Iterable


__all__ = ["BLOCKING", "Check", "Verdict", "release_blocked"]

# UNKNOWN blocks like FAIL: missing information is never an implied authorization (spec §13.6).
BLOCKING: frozenset[Verdict] = frozenset({Verdict.FAIL, Verdict.UNKNOWN})


@dataclass(frozen=True)
class Check:
    """Result of one preflight check.

    Attributes:
        name: What an operator calls it, with its subject.
        verdict: Outcome of the check.
        detail: Sanitized explanation; never contains secrets.
        mandatory: Whether a blocking verdict prevents release.
        fix: Where to start when something is wrong.
        code: What it is about, in :mod:`adlab.preflight.register`; the same in every version.
        subject: Which one, if there are several.
    """

    name: str
    verdict: Verdict
    detail: str
    mandatory: bool = True
    fix: str = ""
    code: str = field(kw_only=True)
    subject: str = ""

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
