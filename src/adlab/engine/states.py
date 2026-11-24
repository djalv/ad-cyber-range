"""Run lifecycle state machine (spec §4).

Transitions are explicit and persisted, including when a process is interrupted. Access is
only released in READY/ACTIVE, and only after containment gates pass. Any failure routes to
FAILED/QUARANTINED, where access stays blocked until reconciliation.
"""

from __future__ import annotations

from enum import Enum


class RunState(str, Enum):
    PLANNED = "PLANNED"
    PROVISIONING = "PROVISIONING"
    CONFIGURING = "CONFIGURING"
    VALIDATING = "VALIDATING"
    READY = "READY"
    ACTIVE = "ACTIVE"
    FINISHED = "FINISHED"
    DESTROYING = "DESTROYING"
    DESTROYED = "DESTROYED"
    FAILED = "FAILED"
    QUARANTINED = "QUARANTINED"


# Allowed forward transitions. A run can drop to FAILED/QUARANTINED from any active state.
TRANSITIONS: dict[RunState, set[RunState]] = {
    RunState.PLANNED: {RunState.PROVISIONING, RunState.DESTROYED},
    RunState.PROVISIONING: {RunState.CONFIGURING, RunState.FAILED},
    RunState.CONFIGURING: {RunState.VALIDATING, RunState.FAILED},
    RunState.VALIDATING: {RunState.READY, RunState.QUARANTINED, RunState.FAILED},
    RunState.READY: {RunState.ACTIVE, RunState.FINISHED, RunState.QUARANTINED},
    RunState.ACTIVE: {RunState.FINISHED, RunState.QUARANTINED},
    RunState.FINISHED: {RunState.DESTROYING},
    RunState.DESTROYING: {RunState.DESTROYED, RunState.FAILED},
    RunState.DESTROYED: set(),
    RunState.FAILED: {RunState.DESTROYING, RunState.QUARANTINED},
    RunState.QUARANTINED: {RunState.DESTROYING},
}

# States in which the student's VPN access may be open.
ACCESS_OPEN_STATES: frozenset[RunState] = frozenset({RunState.READY, RunState.ACTIVE})


def can_transition(src: RunState, dst: RunState) -> bool:
    """Return True if ``src -> dst`` is a permitted lifecycle transition."""
    return dst in TRANSITIONS.get(src, set())


def access_allowed(state: RunState) -> bool:
    """Student access is only allowed in READY/ACTIVE — never implicitly elsewhere."""
    return state in ACCESS_OPEN_STATES
