"""Use case: give the contract of a run to the student's assistant, fit to leave the controller."""

from __future__ import annotations

from adlab.errors import InvalidTransitionError, RunError
from adlab.models import Briefing
from adlab.service.files import read_file
from adlab.service.runs import find_record
from adlab.service.sanitizing import build_sanitizer
from adlab.service.vault import AGREEMENT_FILE
from adlab.settings import runs_dir


def find_briefing(run_id: str | None = None) -> Briefing:
    """Find the contract that a run's student got with the access.

    It is the file they already have. What their mode does not tell them was left out when it was
    written (ADR-0049), so nothing about the run is read here but its identifier.

    Args:
        run_id: The run; the active one if omitted.

    Returns:
        The contract, line by line sanitized.

    Raises:
        InvalidTransitionError: If nobody got access to the run yet.
        RunError: If there is no such run, or it cannot be read.
    """
    record = find_record(run_id)
    if record is None:
        msg = "there is no active run"
        raise RunError(msg)
    path = runs_dir() / record.run_id / AGREEMENT_FILE
    if not path.exists():
        msg = f"{record.run_id} has no contract yet: adlab vpn export writes it"
        raise InvalidTransitionError(msg)
    sanitizer = build_sanitizer(record.run_id)
    lines = read_file(path, RunError).splitlines()
    return Briefing(run_id=record.run_id, text="\n".join(map(sanitizer.apply, lines)))
