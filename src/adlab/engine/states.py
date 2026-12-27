"""Run lifecycle state machine (spec §4).

Transitions are explicit and persisted, including when a process is interrupted. Access is
only released in READY/ACTIVE, and only after containment gates pass. Any failure routes to
FAILED/QUARANTINED, where access stays blocked until reconciliation. A deployment that stopped
before its gates may be resumed, always through PROVISIONING (ADR-0026).
"""

from __future__ import annotations

from enum import Enum


class RunState(str, Enum):
    """Lifecycle state of a run; values are persisted, so renaming one is a breaking change."""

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
    # Access was never open before READY, so there is no window to finish first.
    RunState.VALIDATING: {
        RunState.READY,
        RunState.DESTROYING,
        RunState.QUARANTINED,
        RunState.FAILED,
    },
    RunState.READY: {RunState.ACTIVE, RunState.FINISHED, RunState.QUARANTINED},
    RunState.ACTIVE: {RunState.FINISHED, RunState.QUARANTINED},
    RunState.FINISHED: {RunState.DESTROYING},
    RunState.DESTROYING: {RunState.DESTROYED, RunState.FAILED},
    RunState.DESTROYED: set(),
    # Provisioning again is only for a deployment that stopped half-way: RunRecord.is_resumable.
    RunState.FAILED: {RunState.PROVISIONING, RunState.DESTROYING, RunState.QUARANTINED},
    RunState.QUARANTINED: {RunState.DESTROYING},
}

# Where a deployment may stop and be resumed: Terraform and the Ansible phases converge, so both
# can run again. Later states can not: a gate's verdict is never carried over (ADR-0026).
RESUMABLE_STATES: frozenset[RunState] = frozenset(
    {RunState.PLANNED, RunState.PROVISIONING, RunState.CONFIGURING}
)

# States in which the student's VPN access may be open.
ACCESS_OPEN_STATES: frozenset[RunState] = frozenset({RunState.READY, RunState.ACTIVE})


def can_transition(src: RunState, dst: RunState) -> bool:
    """Tell whether a lifecycle transition is permitted.

    Args:
        src: Current state.
        dst: Requested next state.

    Returns:
        True if ``src -> dst`` is listed in ``TRANSITIONS``.
    """
    return dst in TRANSITIONS.get(src, set())


def access_allowed(state: RunState) -> bool:
    """Tell whether the student's access may be open in a state.

    Args:
        state: State to check.

    Returns:
        True only for READY and ACTIVE; access is never implied anywhere else (ADR-0012).
    """
    return state in ACCESS_OPEN_STATES
