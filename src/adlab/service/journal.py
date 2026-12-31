"""The records of the changes to the platform: while one is unfinished, nobody enters the lab."""

from __future__ import annotations

import os
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import AwareDatetime, BaseModel, ValidationError

from adlab.errors import AdlabError, InstallationError, ProviderError
from adlab.settings import gateway_journal_path, platform_journal_path

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from pathlib import Path


class Phase(str, Enum):
    """The steps of a change to the gateway (spec §13.5) or to the provider.

    Discovery is the plan itself: it changes nothing and leaves no entry.
    """

    PROTECTION = "protection"
    CONFIGURATION = "configuration"
    APPLICATION = "application"
    VERIFICATION = "verification"
    RELEASE = "release"
    RESTORE = "restore"
    # On the provider.
    FILES = "files"  # the installation's own, on the controller
    HOST = "host"
    SECRET = "secret"  # noqa: S105  # a token's, from the host to the store
    IMAGES = "images"


class Outcome(str, Enum):
    """How a step went."""

    STARTED = "started"
    DONE = "done"
    FAILED = "failed"


class Entry(BaseModel):
    """One line of a record; it never holds a secret.

    Attributes:
        command: The one that makes the change; empty for the gateway, which has only one.
        revision: What the gateway had before the change.
        detail: What it is about, or why it failed.
    """

    at: AwareDatetime
    plan_id: str
    phase: Phase
    outcome: Outcome
    command: str = ""
    revision: str = ""
    detail: str = ""


@dataclass(frozen=True)
class Journal:
    """The record of one thing's changes.

    Attributes:
        subject: What changes.
        ends: The phases that leave it as somebody wanted it, once they are done.
        way_out: What to do about a change that stopped.
    """

    get_path: Callable[[], Path]
    subject: str
    ends: frozenset[Phase]
    way_out: str

    def record(self, entry: Entry) -> None:
        """Add an entry, on the disk before anything else happens.

        Args:
            entry: The entry.

        Raises:
            ProviderError: If it cannot be written.
        """
        path = self.get_path()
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

    @contextmanager
    def phase(self, entry: Entry) -> Iterator[None]:
        """Write down that a step starts, and how it ends.

        A killed process writes nothing more, which says the same as a failure: it is unfinished.

        Args:
            entry: The step.

        Raises:
            InstallationError: If the step failed, with what to do about it.
        """
        self.record(entry)
        try:
            yield
        except AdlabError as exc:
            self.record(_finish(entry, Outcome.FAILED, str(exc)))
            msg = (
                f"stopped in {entry.phase.value}: {exc}\n"
                "The engine lets nobody into the lab until this is settled: "
                f"{self._describe_way_out(entry)}"
            )
            raise InstallationError(msg) from exc
        self.record(_finish(entry, Outcome.DONE, entry.detail))

    def find_unfinished(self) -> tuple[Entry, ...]:
        """List the entries since the last change that ended.

        Returns:
            The entries, the oldest first; none if everything is settled.

        Raises:
            ProviderError: If the record cannot be read: a change could be unfinished.
        """
        path = self.get_path()
        try:
            entries = [Entry.model_validate_json(line) for line in _read_lines(path)]
        except (OSError, ValidationError) as exc:
            msg = f"cannot read {path}, the record of the changes of {self.subject}"
            raise ProviderError(msg) from exc
        ends = [
            number
            for number, entry in enumerate(entries, 1)
            if entry.outcome is Outcome.DONE and entry.phase in self.ends
        ]
        return tuple(entries[ends[-1] if ends else 0 :])

    def require_settled(self) -> None:
        """Refuse to go on while a change is unfinished.

        Raises:
            ProviderError: If one is, or if that cannot be known.
        """
        unfinished = self.find_unfinished()
        if unfinished:
            last = unfinished[-1]
            what = f"adlab {last.command}" if last.command else f"the last change of {self.subject}"
            msg = f"{what} stopped in {last.phase.value}: {self._describe_way_out(last)}"
            raise ProviderError(msg)

    def _describe_way_out(self, entry: Entry) -> str:
        return self.way_out.format(command=entry.command)


GATEWAY = Journal(
    gateway_journal_path,
    "the gateway",
    frozenset({Phase.RELEASE, Phase.RESTORE}),
    "run `adlab gateway` again to finish it, or `adlab gateway --restore` to undo it",
)
PLATFORM = Journal(
    platform_journal_path,
    "the platform",
    frozenset({Phase.VERIFICATION}),
    "run `adlab {command}` again, which goes on from what is there",
)


def make_entry(plan_id: str, phase: Phase, *, command: str = "", revision: str = "") -> Entry:
    """Make the entry of a step that starts now.

    Args:
        plan_id: The plan that is applied.
        phase: The step.
        command: The command that applies it, if there are several.
        revision: What the gateway had before the change.

    Returns:
        The entry.
    """
    return Entry(
        at=datetime.now(UTC),
        plan_id=plan_id,
        phase=phase,
        outcome=Outcome.STARTED,
        command=command,
        revision=revision,
    )


def require_settled_platform() -> None:
    """Refuse to go on while a change to the gateway or to the provider is unfinished.

    Raises:
        ProviderError: If one is, or if that cannot be known.
    """
    GATEWAY.require_settled()
    PLATFORM.require_settled()


def _finish(entry: Entry, outcome: Outcome, detail: str) -> Entry:
    update = {"at": datetime.now(UTC), "outcome": outcome, "detail": detail}
    return entry.model_copy(update=update)


def _read_lines(path: Path) -> list[str]:
    try:
        return path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
