"""When a student may be in a run, and how that ends (``adlab finish``, spec §15.2)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.contract import REMEDIATION_WINDOW
from adlab.engine.disclosure import DISCLOSURES
from adlab.engine.runs import RunRegistry
from adlab.engine.states import ENGAGEMENT_STATES, RunState
from adlab.errors import RunError
from adlab.service.backends import build_backend
from adlab.service.scenarios import load_engagement
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from datetime import datetime

    from adlab.engine.runs import RunRecord
    from adlab.service.backends import Backend

# What a finished window leaves; closing one of them again changes nothing.
CLOSED_STATES = frozenset({RunState.FINISHED, RunState.REMEDIATING})


@dataclass(frozen=True)
class AccessWindow:
    """The time a student has in a run: the engagement's, or the fix's once that started."""

    opened_at: datetime
    closes_at: datetime


def find_window(record: RunRecord) -> AccessWindow:
    """Find the window a run is in, or the last one it had.

    Args:
        record: The run.

    Returns:
        The window.

    Raises:
        RunError: If nobody was let into the run.
    """
    fix_started = record.entered_at(RunState.REMEDIATING)
    if fix_started is not None:
        return AccessWindow(fix_started, fix_started + REMEDIATION_WINDOW)
    if record.activated_at is None:
        msg = f"nobody was let into run '{record.run_id}'"
        raise RunError(msg)
    duration = load_engagement(record.scenario).window.duration
    return AccessWindow(record.activated_at, record.activated_at + duration)


def find_report_due(record: RunRecord) -> datetime | None:
    """Find until when a run's report is taken.

    Args:
        record: The run.

    Returns:
        The time; ``None`` if its mode sets none, or the engagement is not over.
    """
    ended_at = record.entered_at(RunState.FINISHED)
    due = DISCLOSURES[record.mode].report_due
    return None if ended_at is None or due is None else ended_at + due


def finish_run(run_id: str, backend: Backend | None = None) -> RunState:
    """Shut the student out for good and check that they are out.

    The operator calls it, or the alarm of the window does. An engagement moves to FINISHED; the
    window of the fix only closes. Finishing twice changes nothing, so it does not matter which of
    them comes first.

    Args:
        run_id: The run.
        backend: The adapters; the installation's own if ``None``.

    Returns:
        The state the run is in now.

    Raises:
        RunError: If the run is unknown, or has no window to close.
        ProviderError: If the gateway did not confirm it: the access may still be open, and the
            run stays as it was.
    """
    registry = RunRegistry(runs_dir())
    with registry.writing() as writer:
        record = registry.get(run_id)
        if record.state not in ENGAGEMENT_STATES | CLOSED_STATES:
            msg = f"run '{run_id}' is {record.state.value}: it has no engagement to end"
            raise RunError(msg)
        backend = backend or build_backend()
        if record.state in ENGAGEMENT_STATES or record.access_open:
            backend.gateway.revoke()
            record = writer.record_access(run_id, is_open=False)
        if record.state in ENGAGEMENT_STATES:
            record = writer.transition(run_id, RunState.FINISHED, "engagement ended")
        backend.alarm.cancel(run_id)
        return record.state
