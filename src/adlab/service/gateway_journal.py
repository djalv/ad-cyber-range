"""The record of every change to the gateway: while one is unfinished, nobody enters the lab."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import AwareDatetime, BaseModel, ValidationError

from adlab.errors import ProviderError
from adlab.settings import gateway_journal_path

if TYPE_CHECKING:
    from pathlib import Path


class Phase(str, Enum):
    """The steps of a change, in order (spec §13.5), and the way back.

    Discovery is the plan itself: it changes nothing and leaves no entry.
    """

    PROTECTION = "protection"
    CONFIGURATION = "configuration"
    APPLICATION = "application"
    VERIFICATION = "verification"
    RELEASE = "release"
    RESTORE = "restore"


class Outcome(str, Enum):
    """How a step went."""

    STARTED = "started"
    DONE = "done"
    FAILED = "failed"


class Entry(BaseModel):
    """One line of the record; it never holds a secret.

    Attributes:
        revision: What the gateway had before the change.
        detail: What it is about, or why it failed.
    """

    at: AwareDatetime
    plan_id: str
    phase: Phase
    outcome: Outcome
    revision: str
    detail: str = ""

    @property
    def ends_a_change(self) -> bool:
        """Whether the gateway is as somebody wanted it after this."""
        return self.outcome is Outcome.DONE and self.phase in {Phase.RELEASE, Phase.RESTORE}


def record(entry: Entry) -> None:
    """Add an entry, on the disk before anything else happens.

    Args:
        entry: The entry.

    Raises:
        ProviderError: If it cannot be written.
    """
    path = gateway_journal_path()
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(entry.model_dump_json() + "\n")
            handle.flush()
            os.fsync(fd)
    except OSError as exc:
        msg = f"cannot write {path}: {exc}"
        raise ProviderError(msg) from exc


def make_entry(plan_id: str, phase: Phase, revision: str) -> Entry:
    """Make the entry of a step that starts now.

    Args:
        plan_id: The plan that is applied.
        phase: The step.
        revision: What the gateway had before the change.

    Returns:
        The entry.
    """
    now = datetime.now(UTC)
    return Entry(at=now, plan_id=plan_id, phase=phase, outcome=Outcome.STARTED, revision=revision)


def find_unfinished() -> tuple[Entry, ...]:
    """List the entries since the last change that ended.

    Returns:
        The entries, the oldest first; none if the gateway is settled.

    Raises:
        ProviderError: If the record cannot be read: a change could be unfinished.
    """
    path = gateway_journal_path()
    try:
        lines = _read_lines(path)
        entries = [Entry.model_validate_json(line) for line in lines]
    except (OSError, ValidationError) as exc:
        msg = f"cannot read {path}, the record of the gateway's changes"
        raise ProviderError(msg) from exc
    ends = [number for number, entry in enumerate(entries, 1) if entry.ends_a_change]
    return tuple(entries[ends[-1] if ends else 0 :])


def require_settled_gateway() -> None:
    """Refuse to go on while a change to the gateway is unfinished.

    Raises:
        ProviderError: If one is, or if that cannot be known.
    """
    unfinished = find_unfinished()
    if unfinished:
        msg = (
            f"the last change of the gateway stopped in {unfinished[-1].phase.value}: "
            "run `adlab gateway` to finish it, or `adlab gateway --restore` to undo it"
        )
        raise ProviderError(msg)


def _read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
