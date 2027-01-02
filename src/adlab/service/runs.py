"""Use cases: where a run is (``adlab status``), and every run there was (``adlab runs``)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import TYPE_CHECKING

from adlab.engine.disclosure import hides_family
from adlab.engine.runs import RunRegistry
from adlab.engine.states import RunState
from adlab.errors import RunError
from adlab.service.engagements import find_report_due, find_window
from adlab.service.gates import load_gate_results
from adlab.service.steps import COMMON_STEPS
from adlab.service.vault import FACTS_FILE
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.runs import PhaseEntry, RunRecord, StepRun
    from adlab.models import Mode
    from adlab.validation.gates import GateResult


@dataclass(frozen=True)
class StudentAccess:
    """The student's way into a run, as the engine last left it.

    Attributes:
        is_open: Whether they may be able to get in.
        opened_at: When they first got in, or back in for the fix; ``None`` if never.
        minutes_left: What is left of that window while the access is open, negative once it is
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
        steps: How each step went; a hidden family's own phases have numbers for names.
        images: The template each image was cloned from; none when the mode hides the family.
        tools: Version of the code and of each tool that built it.
        used_resources: Provider references of all it ever owned.
        report_due_at: Until when its report is taken; ``None`` if it was handed in, the mode sets
            no time, or the engagement is not over.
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
    steps: tuple[StepRun, ...]
    images: dict[str, int]
    tools: dict[str, str]
    used_resources: tuple[str, ...]
    report_due_at: datetime | None


class Outcome(StrEnum):
    """How a run ended."""

    OPEN = "not destroyed yet"
    USED = "used"  # a student got in
    NOT_USED = "never used"  # it was ready, and nobody got in
    FAILED = "never ready"
    QUARANTINED = "quarantined"


@dataclass(frozen=True)
class PastRun:
    """One line of the list of runs: never the seed, and the family only if the mode allows.

    Attributes:
        scenario: The family's identifier; ``None`` when the mode hides it.
        variant: The exercise variant; ``None`` when the mode hides the family.
        minutes_to_ready: From its creation to the first time it was READY; ``None`` if never.
        minutes: From its creation to its destruction, or to now.
    """

    run_id: str
    mode: Mode
    scenario: str | None
    variant: str | None
    state: RunState
    outcome: Outcome
    started_at: datetime
    minutes_to_ready: int | None
    minutes: int

    @property
    def is_open(self) -> bool:
        """Whether it still holds resources, or may."""
        return self.outcome is Outcome.OPEN


def list_past_runs(root: Path | None = None, now: datetime | None = None) -> tuple[PastRun, ...]:
    """List every run there was, the active one included.

    Args:
        root: Directory that holds the runs; defaults to the installation's.
        now: The time to count an active run's duration to; defaults to the clock's.

    Returns:
        The runs, the newest first.

    Raises:
        RunError: If a record is unusable.
    """
    records = RunRegistry(root or runs_dir()).list_runs()
    runs = [_summarize(record, now or datetime.now(UTC)) for record in records]
    return tuple(sorted(runs, key=lambda run: run.started_at, reverse=True))


def find_record(run_id: str | None = None) -> RunRecord | None:
    """Find a run's record for an answer that leaves the controller.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        The record, or ``None`` when no id was given and no run is active.

    Raises:
        RunError: If the given run is unknown, which names it, or if a record is unusable. What is
            wrong in a record is not said: it may be the family, and nobody can tell whether the
            mode hides it.
    """
    registry = RunRegistry(runs_dir())
    try:
        return registry.find_active() if run_id is None else registry.get(run_id)
    except RunError:
        if run_id is not None and not (registry.root / run_id).exists():
            raise
        msg = "the record of the run cannot be read; adlab status says more"
        raise RunError(msg) from None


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
    hidden = hides_family(record.mode)
    has_report = (registry.root / record.run_id / FACTS_FILE).exists()
    waits_for_report = record.state is RunState.FINISHED and not has_report
    return RunStatus(
        run_id=record.run_id,
        mode=record.mode,
        scenario=None if hidden else record.scenario,
        state=record.state,
        access=_describe_access(record, now or datetime.now(UTC)),
        failure=registry.explain_stop(record),
        resumable=record.is_resumable,
        history=record.history,
        gates=load_gate_results(registry.root / record.run_id, record.mode),
        steps=_hide_steps(record.steps) if hidden else record.steps,
        images={} if hidden else record.images,
        tools=record.tools,
        used_resources=record.used_resources,
        report_due_at=find_report_due(record) if waits_for_report else None,
    )


def _hide_steps(steps: tuple[StepRun, ...]) -> tuple[StepRun, ...]:
    """Number the family's own phases, and leave the reasons, which name its machines, out."""
    phases = dict.fromkeys(step.name for step in steps if step.name not in COMMON_STEPS)
    numbers = {name: f"phase {number}" for number, name in enumerate(phases, start=1)}
    return tuple(
        step.model_copy(
            update={
                "name": numbers.get(step.name, step.name),
                "failure": "failed" if step.failure else "",
            }
        )
        for step in steps
    )


def _summarize(record: RunRecord, now: datetime) -> PastRun:
    hidden = hides_family(record.mode)
    entered = {entry.state: entry.at for entry in reversed(record.history)}  # the first time
    started_at = record.history[0].at
    ready_at = entered.get(RunState.READY)
    ended_at = entered.get(RunState.DESTROYED, now)
    return PastRun(
        run_id=record.run_id,
        mode=record.mode,
        scenario=None if hidden else record.scenario,
        variant=None if hidden else record.variant,
        state=record.state,
        outcome=_judge(frozenset(entered)),
        started_at=started_at,
        minutes_to_ready=None if ready_at is None else _count_minutes(started_at, ready_at),
        minutes=_count_minutes(started_at, ended_at),
    )


def _judge(entered: frozenset[RunState]) -> Outcome:
    if RunState.DESTROYED not in entered:
        return Outcome.OPEN
    if RunState.QUARANTINED in entered:
        return Outcome.QUARANTINED
    if RunState.ACTIVE in entered:
        return Outcome.USED
    return Outcome.NOT_USED if RunState.READY in entered else Outcome.FAILED


def _count_minutes(start: datetime, end: datetime) -> int:
    return (end - start) // timedelta(minutes=1)


def _describe_access(record: RunRecord, now: datetime) -> StudentAccess:
    opened_at = record.activated_at
    if not record.access_open or opened_at is None:
        return StudentAccess(record.access_open, opened_at, minutes_left=None)
    window = find_window(record)
    minutes_left = (window.closes_at - now) // timedelta(minutes=1)
    return StudentAccess(is_open=True, opened_at=window.opened_at, minutes_left=minutes_left)
