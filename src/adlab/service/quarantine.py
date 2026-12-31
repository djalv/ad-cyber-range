"""Isolate a run that something outside the lab can reach, or that reaches outside (ADR-0012)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.states import RunState
from adlab.errors import AdlabError
from adlab.service.steps import QUARANTINE_STEP

if TYPE_CHECKING:
    from adlab.engine.ports import Provisioner
    from adlab.engine.runs import RunWriter
    from adlab.service.steps import Steps


def quarantine_run(
    run_id: str, reason: str, writer: RunWriter, steps: Steps, provisioner: Provisioner
) -> str:
    """Move a run to QUARANTINED and power it off: it can only be destroyed now.

    Args:
        run_id: The run.
        reason: Why, without secrets.
        writer: The registry's writer, with the lock held.
        steps: The operation's steps.
        provisioner: What runs its VMs.

    Returns:
        What was done, for the operator.
    """
    writer.transition(run_id, RunState.QUARANTINED, reason)
    advice = f"close the boundary, then: adlab destroy {run_id}"
    try:
        with steps.step(QUARANTINE_STEP) as log:
            provisioner.power_off(run_id, log)
    except (AdlabError, OSError) as exc:
        problem = steps.mask.apply(str(exc))
        return f"QUARANTINED, but its VMs could not be powered off: {problem}\n{advice}"
    return f"QUARANTINED, with its VMs powered off\n{advice}"
