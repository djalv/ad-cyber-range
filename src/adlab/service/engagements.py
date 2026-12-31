"""Use case: end an engagement (``adlab finish``, spec §15.2)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState, access_allowed
from adlab.errors import RunError
from adlab.service.backends import build_backend
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from adlab.service.backends import Backend


def finish_run(run_id: str, backend: Backend | None = None) -> None:
    """Shut the student out for good, check that they are out, and move the run to FINISHED.

    The operator calls it, or the alarm of the run's window does. Finishing a finished run changes
    nothing, so it does not matter which of them comes first.

    Args:
        run_id: The run.
        backend: The adapters; the installation's own if ``None``.

    Raises:
        RunError: If the run is unknown, or has no engagement to end.
        ProviderError: If the gateway did not confirm it: the access may still be open, and the
            run stays as it was.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        state = registry.get(run_id).state
        if state is not RunState.FINISHED and not access_allowed(state):
            msg = f"run '{run_id}' is {state.value}: it has no engagement to end"
            raise RunError(msg)
        backend = backend or build_backend()
        if state is not RunState.FINISHED:
            backend.gateway.revoke()
            writer.record_access(run_id, is_open=False)
            writer.transition(run_id, RunState.FINISHED, "engagement ended")
        backend.alarm.cancel(run_id)
