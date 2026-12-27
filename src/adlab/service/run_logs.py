"""Use case: read what each phase of a run said (``adlab logs``).

The logs were masked as they were written (:mod:`adlab.engine.logs`), so they hold no secret. They
do name the family's phases and machines.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from adlab.engine.logs import LOG_SUFFIX
from adlab.engine.runs import LOGS_DIR, RunRegistry
from adlab.errors import RunError
from adlab.service.gates import HIDDEN_FAMILY_MODES
from adlab.settings import runs_dir

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class RunLog:
    """One phase's log."""

    phase: str
    updated_at: datetime


def list_run_logs(run_id: str, *, reveal: bool = False) -> tuple[RunLog, ...]:
    """List a run's logs, the one written last at the end.

    Args:
        run_id: The run.
        reveal: Whether to list them although the run's mode hides the family they name.

    Returns:
        The logs; none if the run never started.

    Raises:
        RunError: If the run is unknown, or if its mode hides the family and ``reveal`` is false.
    """
    paths = _find_logs(run_id, reveal=reveal)
    logs = (
        RunLog(name, datetime.fromtimestamp(path.stat().st_mtime, UTC))
        for name, path in paths.items()
    )
    return tuple(sorted(logs, key=lambda log: log.updated_at))


def read_run_log(run_id: str, phase: str, *, reveal: bool = False) -> str:
    """Read one phase's log.

    Args:
        run_id: The run.
        phase: The phase, as :func:`list_run_logs` names it.
        reveal: Whether to read it although the run's mode hides the family it names.

    Returns:
        The text, without the control characters a machine of the lab could move the operator's
        terminal with.

    Raises:
        RunError: If there is no such log, or if the mode hides the family and ``reveal`` is false.
    """
    paths = _find_logs(run_id, reveal=reveal)
    if phase not in paths:
        msg = f"run '{run_id}' has no log of {phase!r}; it has {', '.join(sorted(paths)) or 'none'}"
        raise RunError(msg)
    text = paths[phase].read_text(encoding="utf-8", errors="replace")
    return "".join(char for char in text if char.isprintable() or char in "\n\t")


def _find_logs(run_id: str, *, reveal: bool) -> dict[str, Path]:
    registry = RunRegistry(runs_dir())
    record = registry.get(run_id)
    if record.mode in HIDDEN_FAMILY_MODES and not reveal:
        msg = (
            f"run '{run_id}' is in {record.mode.value} mode and its logs give the family away; "
            "add --reveal to read them anyway"
        )
        raise RunError(msg)
    directory = registry.root / run_id / LOGS_DIR
    return {path.stem: path for path in directory.glob(f"*{LOG_SUFFIX}")}
