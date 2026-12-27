"""Use case: report where a run is in its lifecycle (``adlab status``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.runs import RunRegistry
from adlab.service.gates import HIDDEN_FAMILY_MODES, load_gate_results
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.runs import PhaseEntry, RunRecord
    from adlab.engine.states import RunState
    from adlab.models import Mode
    from adlab.validation.gates import GateResult


@dataclass(frozen=True)
class RunStatus:
    """What may be shown about a run: never its seed, and its family only if the mode allows.

    Attributes:
        run_id: The run's public identifier.
        mode: Disclosure level of the run.
        scenario: The family's identifier; ``None`` when the mode hides it.
        state: Current lifecycle state.
        history: Every state the run entered, oldest first.
        gates: The recorded verdicts, without their evidence when the mode hides the family.
    """

    run_id: str
    mode: Mode
    scenario: str | None
    state: RunState
    history: tuple[PhaseEntry, ...]
    gates: tuple[GateResult, ...]


def find_run_status(run_id: str | None = None, root: Path | None = None) -> RunStatus | None:
    """Find the status of a run, or of the active one.

    Args:
        run_id: The run to report; ``None`` means the active run.
        root: Directory that holds the runs; defaults to the installation's.

    Returns:
        The status, or ``None`` when no id was given and no run is active.

    Raises:
        RunError: If the given run is unknown or a record is unusable.
    """
    registry = RunRegistry(root or runs_dir())
    record = registry.find_active() if run_id is None else registry.get(run_id)
    return None if record is None else _build_status(record, registry.root / record.run_id)


def _build_status(record: RunRecord, run_dir: Path) -> RunStatus:
    return RunStatus(
        run_id=record.run_id,
        mode=record.mode,
        scenario=None if record.mode in HIDDEN_FAMILY_MODES else record.scenario,
        state=record.state,
        history=record.history,
        gates=load_gate_results(run_dir, record.mode),
    )
