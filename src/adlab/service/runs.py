"""Use case: report where a run is in its lifecycle (``adlab status``)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from adlab.engine.runs import RunRegistry
from adlab.service.gates import HIDDEN_FAMILY_MODES, load_gate_results
from adlab.service.scenarios import load_window
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.runs import PhaseEntry, RunRecord
    from adlab.engine.states import RunState
    from adlab.models import Mode
    from adlab.validation.gates import GateResult


@dataclass(frozen=True)
class StudentAccess:
    """The student's way into a run, as the engine last left it.

    Attributes:
        is_open: Whether they may be able to get in.
        opened_at: When they first got in, which starts the engagement; ``None`` if never.
        minutes_left: What is left of the engagement while the access is open, negative once it is
            over; ``None`` while it is closed.
    """

    is_open: bool
    opened_at: datetime | None
    minutes_left: int | None


@dataclass(frozen=True)
class RunStatus:
    """What may be shown about a run: never its seed, and its family only if the mode allows.

    Attributes:
        run_id: The run's public identifier.
        mode: Disclosure level of the run.
        scenario: The family's identifier; ``None`` when the mode hides it.
        state: Current lifecycle state.
        access: The student's access.
        failure: The step that stopped it and why, as far as the mode allows; empty if none did.
        resumable: Whether its deployment can continue from where it stopped.
        history: Every state the run entered, oldest first.
        gates: The recorded verdicts, without their evidence when the mode hides the family.
    """

    run_id: str
    mode: Mode
    scenario: str | None
    state: RunState
    access: StudentAccess
    failure: str
    resumable: bool
    history: tuple[PhaseEntry, ...]
    gates: tuple[GateResult, ...]


def find_run_status(
    run_id: str | None = None, root: Path | None = None, now: datetime | None = None
) -> RunStatus | None:
    """Find the status of a run, or of the active one.

    Args:
        run_id: The run to report; ``None`` means the active run.
        root: Directory that holds the runs; defaults to the installation's.
        now: The time to count the engagement to; defaults to the clock's.

    Returns:
        The status, or ``None`` when no id was given and no run is active.

    Raises:
        AdlabError: If the given run is unknown, or a record or the family's contract is unusable.
    """
    registry = RunRegistry(root or runs_dir())
    record = registry.find_active() if run_id is None else registry.get(run_id)
    if record is None:
        return None
    return RunStatus(
        run_id=record.run_id,
        mode=record.mode,
        scenario=None if record.mode in HIDDEN_FAMILY_MODES else record.scenario,
        state=record.state,
        access=_describe_access(record, now or datetime.now(UTC)),
        failure=registry.explain_stop(record),
        resumable=record.is_resumable,
        history=record.history,
        gates=load_gate_results(registry.root / record.run_id, record.mode),
    )


def _describe_access(record: RunRecord, now: datetime) -> StudentAccess:
    opened_at = record.activated_at
    if not record.access_open or opened_at is None:
        return StudentAccess(record.access_open, opened_at, minutes_left=None)
    window = timedelta(minutes=load_window(record.scenario))
    minutes_left = (opened_at + window - now) // timedelta(minutes=1)
    return StudentAccess(is_open=True, opened_at=opened_at, minutes_left=minutes_left)
