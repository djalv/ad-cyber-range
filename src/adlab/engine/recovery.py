"""Whether an operation on a run may be tried again. The answer is a rule (ADR-0060).

Nothing here tries anything. adlab itself only repeats two things, and both end: it waits for the
machines it has just made to answer, and for the containment probe to boot.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.states import RunState
from adlab.errors import CapacityError, CredentialsError
from adlab.models import Retry

if TYPE_CHECKING:
    from collections.abc import Sequence

    from adlab.engine.runs import StepRun

MAX_SAME_FAILURES = 3
# They end the same until somebody changes something.
NEEDS_CORRECTION = frozenset({CredentialsError.code, CapacityError.code})


def judge_retry(state: RunState, steps: Sequence[StepRun]) -> Retry:
    """Judge whether the last operation may be tried again.

    Args:
        state: The run's state.
        steps: The steps of every operation on it, oldest first; at least one.

    Returns:
        What has to come first, if anything can be tried at all.
    """
    if state is RunState.QUARANTINED:
        return Retry.NEVER
    last = steps[-1]
    if last.ended_at is None:
        return Retry.RECONCILE_FIRST
    if state is not RunState.FAILED and not last.failure:
        return Retry.NOT_NEEDED
    if last.code in NEEDS_CORRECTION or _count_same_failures(steps) >= MAX_SAME_FAILURES:
        return Retry.CORRECT_FIRST
    return Retry.AFTER_APPROVAL


def _count_same_failures(steps: Sequence[StepRun]) -> int:
    """Count how often the last step has stopped in the same way, one time after the other."""
    last, count = steps[-1], 0
    for step in reversed(steps):
        if step.name != last.name:
            continue
        if not step.failure or step.code != last.code:
            break
        count += 1
    return count
