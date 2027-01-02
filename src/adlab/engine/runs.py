"""Run registry: each run's persisted record, its events and the installation lock (spec §4).

A run's directory holds ``run.json`` (the record: state and phase history) and ``events.jsonl``
(one line per change; ``from`` and ``to`` are equal when the state stayed the same). ``run.json``
is the authority: it is replaced atomically, so an interrupted process leaves the previous record
or the new one, never half of one.

Anyone may read. Changing a run requires the installation lock, which the kernel releases when
its holder dies, so a crash never leaves a stale lock behind.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)

from adlab.engine.capacity import Reservation
from adlab.engine.migrations import RUN_STEPS, VERSION, migrate, needs_migration
from adlab.engine.states import RESUMABLE_STATES, RunState, can_transition
from adlab.errors import InvalidTransitionError, RunError, RunLockedError, VersionError
from adlab.models import Mode, Placement
from adlab.models.family import HARDENED_VARIANT

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping
    from pathlib import Path

    from adlab.models import ScenarioManifest

RECORD_FILE = "run.json"
EVENTS_FILE = "events.jsonl"
LOCK_FILE = ".lock"
TFVARS_FILE = "run.auto.tfvars.json"  # the run's definition, for Terraform
INVENTORY_FILE = "inventory.yml"
SECRETS_DIR = "secrets"  # the run's passwords, for Ansible
LOGS_DIR = "logs"  # one file per phase
TEMPORARY_SUFFIX = ".tmp"
PRIVATE_FILE = 0o600
PRIVATE_DIR = 0o700

# The same rule as terraform/stacks/run/run.sh, which shares the run's directory. It also keeps
# path separators and dots out, so an id can never point outside the registry.
RUN_ID = re.compile(r"[a-z0-9][a-z0-9-]{2,62}")


class PhaseEntry(BaseModel):
    """One state the run entered, and when."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    state: RunState
    at: AwareDatetime


class StepRun(BaseModel):
    """One step of an operation on a run, as it went.

    Attributes:
        ended_at: ``None`` while it is under way, and for good if its process died.
        failure: Why it stopped, without secrets; empty if it did not.
        code: The code of what stopped it; empty if nothing did, or if nobody wrote it down.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    started_at: AwareDatetime
    ended_at: AwareDatetime | None = None
    failure: str = ""
    code: str = ""


class RunRecord(BaseModel):
    """What the engine knows about a run; it never holds a secret.

    Attributes:
        resources: Provider references of what the run owns, e.g. ``qemu/1001``.
        used_resources: All it ever owned, which a destroyed run still names.
        images: VM id of the template each of its images was cloned from.
        tools: Version of the code and of each tool that built it.
        steps: The steps of every operation on it, oldest first.
        completed_phases: Configuration phases already applied, which a resumed deployment skips.
        access_open: Whether the student may be able to get in, as the engine last left the gateway.
        reservations: What the run holds on each node until it is DESTROYED.
    """

    # Validation errors reach the operator's screen; quoting the record would show the seed.
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    schema_version: Literal[4] = 4
    run_id: str
    scenario: str
    revision: int
    seed: int
    mode: Mode
    placement: Placement
    variant: str
    state: RunState
    history: tuple[PhaseEntry, ...] = Field(min_length=1)
    resources: tuple[str, ...] = ()
    completed_phases: tuple[str, ...] = ()
    access_open: bool
    reservations: tuple[Reservation, ...]
    used_resources: tuple[str, ...] = ()
    images: dict[str, int] = Field(default_factory=dict)
    tools: dict[str, str] = Field(default_factory=dict)
    steps: tuple[StepRun, ...] = ()

    @model_validator(mode="after")
    def _state_ends_history(self) -> RunRecord:
        # Access depends on the state (ADR-0012): a record that contradicts itself is unusable.
        if self.history[-1].state is not self.state:
            msg = f"state {self.state.value} is not the last one in the history"
            raise ValueError(msg)
        return self

    @property
    def is_resumable(self) -> bool:
        """Whether the deployment stopped in a state it can continue from."""
        entered = [entry.state for entry in self.history]
        if entered[-1] is RunState.FAILED:
            entered.pop()  # what matters is the state the failure interrupted
        return bool(entered) and entered[-1] in RESUMABLE_STATES

    @property
    def activated_at(self) -> datetime | None:
        """When the student first got in, which starts the engagement; ``None`` if never."""
        return self.entered_at(RunState.ACTIVE)

    def entered_at(self, state: RunState) -> datetime | None:
        """Find when the run first entered a state.

        Args:
            state: The state.

        Returns:
            The time, or ``None`` if it never did.
        """
        return next((entry.at for entry in self.history if entry.state is state), None)


class RunEvent(BaseModel):
    """One line of ``events.jsonl``."""

    model_config = ConfigDict(frozen=True, populate_by_name=True)

    at: AwareDatetime
    source: RunState | None = Field(alias="from")
    target: RunState = Field(alias="to")
    detail: str


class RunRegistry:
    """The runs of one installation, one directory per run.

    Attributes:
        root: Directory that holds the runs.
    """

    def __init__(self, root: Path, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self.root = root
        self._now = now

    def get(self, run_id: str) -> RunRecord:
        """Read a run's record.

        Args:
            run_id: The run's identifier.

        Returns:
            The persisted record.

        Raises:
            RunError: If the id is invalid, the run is unknown or its record is unusable.
        """
        path = _run_dir(self.root, run_id) / RECORD_FILE
        try:
            record = _read_record(path)
        except FileNotFoundError as exc:
            msg = f"no run '{run_id}' in {self.root}"
            raise RunError(msg) from exc
        except (OSError, ValueError, VersionError) as exc:
            msg = f"{path}: cannot read the run's record: {exc}"
            raise RunError(msg) from exc
        if record.run_id != run_id:
            msg = f"{path}: the record belongs to run '{record.run_id}'"
            raise RunError(msg)
        return record

    def find_active(self) -> RunRecord | None:
        """Find the run that still holds resources or may hold them.

        Directories without a record (made by ``run.sh`` alone) are not the engine's runs.

        Returns:
            The run that is not DESTROYED, or ``None``.

        Raises:
            RunError: If a record is unusable: it could be the active run.
        """
        return next((run for run in self.list_runs() if run.state is not RunState.DESTROYED), None)

    def list_runs(self) -> tuple[RunRecord, ...]:
        """Read every run's record, the destroyed ones included.

        Returns:
            The records, in the order of their ids.

        Raises:
            RunError: If a record is unusable.
        """
        paths = sorted(self.root.glob(f"*/{RECORD_FILE}"))
        return tuple(self.get(path.parent.name) for path in paths)

    def list_outdated(self) -> dict[str, int]:
        """List the runs whose records an older version of adlab wrote.

        Returns:
            The version of each record, by the run's id.

        Raises:
            RunError: If a record is unusable.
        """
        documents = {
            run.run_id: _load(self.root / run.run_id / RECORD_FILE) for run in self.list_runs()
        }
        return {
            run_id: document[VERSION]
            for run_id, document in documents.items()
            if needs_migration(document, RUN_STEPS)
        }

    def explain_stop(self, record: RunRecord) -> str:
        """Say why a run is FAILED or QUARANTINED, from its event log.

        Args:
            record: The run.

        Returns:
            The step and the reason; empty if the run did not stop, or if the log does not say.
        """
        if record.state not in {RunState.FAILED, RunState.QUARANTINED}:
            return ""
        path = _run_dir(self.root, record.run_id) / EVENTS_FILE
        try:
            lines = path.read_bytes().splitlines()
            events = [RunEvent.model_validate_json(line) for line in lines]
        except (OSError, ValidationError):
            return ""  # the record is the authority; the log only adds to it
        stopped_at = record.history[-1].at
        stops = (event for event in events if event.source is not event.target)
        return next((event.detail for event in stops if event.at == stopped_at), "")

    def next_run_id(self, installation_id: str) -> str:
        """Choose the id of the installation's next run.

        The id never names the family: in the blind and exam modes it is all the student gets
        (spec §8.1).

        Args:
            installation_id: Identifier of the installation.

        Returns:
            ``<installation_id>-<NNNN>``, one above the highest number used so far.
        """
        pattern = re.compile(rf"{re.escape(installation_id)}-(\d{{4,}})")
        matches = (pattern.fullmatch(path.name) for path in self.root.glob("*"))
        last = max((int(match[1]) for match in matches if match), default=0)
        return f"{installation_id}-{last + 1:04}"

    @contextmanager
    def writing(self) -> Iterator[RunWriter]:
        """Hold the installation lock while changing runs.

        Yields:
            The writer, valid until the block ends.

        Raises:
            RunLockedError: If another operation holds the lock; it never waits.
            RunError: If the lock file cannot be opened.
        """
        try:
            self.root.mkdir(mode=PRIVATE_DIR, parents=True, exist_ok=True)
            fd = os.open(self.root / LOCK_FILE, os.O_RDWR | os.O_CREAT, PRIVATE_FILE)
        except OSError as exc:
            msg = f"cannot open the installation lock: {exc}"
            raise RunError(msg) from exc
        try:
            _lock(fd)
            yield RunWriter(self, self._now)
        finally:
            os.close(fd)  # closing the descriptor releases the lock


class RunWriter:
    """Changes to runs; only :meth:`RunRegistry.writing` hands one out, with the lock held."""

    def __init__(self, registry: RunRegistry, now: Callable[[], datetime]) -> None:
        self._registry = registry
        self._now = now

    def create(
        self,
        run_id: str,
        manifest: ScenarioManifest,
        variant: str = HARDENED_VARIANT,
        reservations: tuple[Reservation, ...] = (),
    ) -> RunRecord:
        """Register a new run in PLANNED.

        Args:
            run_id: Identifier of the new run.
            manifest: The scenario manifest the run comes from, with the run's own seed and mode.
            variant: The exercise variant; the safe one unless another is chosen (ADR-0025).
            reservations: What was set aside for it on each node.

        Returns:
            The persisted record.

        Raises:
            RunError: If the id is invalid or taken, another run is active or the write fails.
        """
        run_dir = _run_dir(self._registry.root, run_id)
        active = self._registry.find_active()
        if active is not None:
            # Basic profile (ADR-0019): the host has room for one run at a time.
            msg = f"run '{active.run_id}' is {active.state.value}; destroy it first"
            raise RunError(msg)
        _create_run_dir(run_dir)
        entry = PhaseEntry(state=RunState.PLANNED, at=self._now())
        record = RunRecord(
            run_id=run_id,
            scenario=manifest.scenario,
            revision=manifest.revision,
            seed=manifest.seed,
            mode=manifest.mode,
            placement=manifest.topology.placement,
            variant=variant,
            state=entry.state,
            history=(entry,),
            access_open=False,
            reservations=reservations,
        )
        held = [
            f"reserved {held.memory_mb} MiB and {held.disk_gb:g} GiB on {held.before.node}"
            for held in reservations
        ]
        event = RunEvent(at=entry.at, source=None, target=entry.state, detail="; ".join(held))
        _persist(run_dir, record, event)
        return record

    def transition(self, run_id: str, state: RunState, detail: str = "") -> RunRecord:
        """Move a run to another state.

        Args:
            run_id: The run's identifier.
            state: The state to enter.
            detail: Sanitized reason for the event log; never a secret.

        Returns:
            The persisted record.

        Raises:
            InvalidTransitionError: If the lifecycle does not allow the change.
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        current = self._registry.get(run_id)
        allowed = can_transition(current.state, state)
        if state is RunState.PROVISIONING and not current.is_resumable:
            allowed = False
        if not allowed:
            msg = f"run '{run_id}': {current.state.value} -> {state.value} is not allowed"
            raise InvalidTransitionError(msg)
        entry = PhaseEntry(state=state, at=self._now())
        record = current.model_copy(update={"state": state, "history": (*current.history, entry)})
        event = RunEvent(at=entry.at, source=current.state, target=state, detail=detail)
        _persist(_run_dir(self._registry.root, run_id), record, event)
        return record

    def record_resources(self, run_id: str, resources: tuple[str, ...]) -> RunRecord:
        """Record what the run owns at the provider, in place of what was recorded before.

        Args:
            run_id: The run's identifier.
            resources: Provider references, e.g. ``qemu/1001``.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        used = self._registry.get(run_id).used_resources
        update = {
            "resources": resources,
            "used_resources": (*used, *(ref for ref in resources if ref not in used)),
        }
        return self._annotate(run_id, update, f"resources: {', '.join(resources) or 'none'}")

    def record_build(
        self, run_id: str, images: Mapping[str, int], tools: Mapping[str, str]
    ) -> RunRecord:
        """Record what the run is built with, next to what was recorded before.

        Args:
            run_id: The run's identifier.
            images: VM id of each template, by the image's name.
            tools: Version of each tool, by its name.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        current = self._registry.get(run_id)
        update = {"images": {**current.images, **images}, "tools": {**current.tools, **tools}}
        return self._annotate(run_id, update, "images and tools recorded")

    def start_step(self, run_id: str, name: str) -> RunRecord:
        """Record that a step of an operation starts.

        Args:
            run_id: The run's identifier.
            name: The step's name.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        step = StepRun(name=name, started_at=self._now())
        steps = (*self._registry.get(run_id).steps, step)
        return self._annotate(run_id, {"steps": steps}, f"step {name} started")

    def end_step(self, run_id: str, failure: str = "", code: str = "") -> RunRecord:
        """Record that the step that started last ended.

        Args:
            run_id: The run's identifier.
            failure: Why it stopped, without secrets; empty if it did not.
            code: The code of what stopped it.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        *before, last = self._registry.get(run_id).steps
        update = {"ended_at": self._now(), "failure": failure, "code": code}
        ended = last.model_copy(update=update)
        detail = f"step {last.name} {'stopped' if failure else 'ended'}"
        return self._annotate(run_id, {"steps": (*before, ended)}, detail)

    def complete_phase(self, run_id: str, phase: str) -> RunRecord:
        """Record a finished configuration phase: the checkpoint a resumed deployment starts from.

        Args:
            run_id: The run's identifier.
            phase: The phase's name.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        current = self._registry.get(run_id)
        if phase in current.completed_phases:
            return current
        completed = (*current.completed_phases, phase)
        return self._annotate(run_id, {"completed_phases": completed}, f"phase {phase} completed")

    def record_access(self, run_id: str, *, is_open: bool) -> RunRecord:
        """Record whether the student may be able to get in.

        Args:
            run_id: The run's identifier.
            is_open: False only once the gateway has confirmed it.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        current = self._registry.get(run_id)
        if current.access_open is is_open:
            return current
        detail = f"access {'open' if is_open else 'closed'}"
        return self._annotate(run_id, {"access_open": is_open}, detail)

    def migrate(self, run_id: str) -> RunRecord:
        """Rewrite a record that an older version of adlab wrote.

        Args:
            run_id: The run's identifier.

        Returns:
            The persisted record.

        Raises:
            RunError: If the run is unknown, its record is unusable or the write fails.
        """
        return self._annotate(run_id, {}, f"record migrated to version {1 + len(RUN_STEPS)}")

    def _annotate(self, run_id: str, update: Mapping[str, object], detail: str) -> RunRecord:
        current = self._registry.get(run_id)
        record = current.model_copy(update=update)
        event = RunEvent(at=self._now(), source=current.state, target=current.state, detail=detail)
        _persist(_run_dir(self._registry.root, run_id), record, event)
        return record


def _load(path: Path) -> dict[str, Any]:
    document = json.loads(path.read_bytes())
    if not isinstance(document, dict):
        msg = "it is not an object"
        raise ValueError(msg)  # noqa: TRY004  # every unusable record is one error for the callers
    return document


def _read_record(path: Path) -> RunRecord:
    try:
        document = migrate(_load(path), RUN_STEPS)
    except (KeyError, TypeError) as exc:  # a step looked for something that is not there
        msg = f"it is not a record of its version: {type(exc).__name__}"
        raise ValueError(msg) from exc
    return RunRecord.model_validate_json(json.dumps(document))


def _run_dir(root: Path, run_id: str) -> Path:
    if not RUN_ID.fullmatch(run_id):
        msg = f"invalid run id {run_id!r}"
        raise RunError(msg)
    return root / run_id


def _lock(fd: int) -> None:
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError as exc:
        msg = "another adlab operation is running on this installation"
        raise RunLockedError(msg) from exc


def _create_run_dir(run_dir: Path) -> None:
    try:
        run_dir.mkdir(mode=PRIVATE_DIR, exist_ok=True)
        # An interrupted creation leaves only the temporary record. Anything else may be the
        # state of real VMs, which a new run must never adopt.
        leftovers = {path.name for path in run_dir.iterdir()} - {RECORD_FILE + TEMPORARY_SUFFIX}
    except OSError as exc:
        msg = f"cannot create {run_dir}: {exc}"
        raise RunError(msg) from exc
    if leftovers:
        msg = f"{run_dir} already exists and is not empty"
        raise RunError(msg)


def _persist(run_dir: Path, record: RunRecord, event: RunEvent) -> None:
    # The record goes first: an interruption in between loses a log line, whose state and time
    # the record's history still has. The other order would log a change that never happened.
    try:
        _replace(run_dir / RECORD_FILE, record.model_dump_json(indent=2) + "\n")
        _append(run_dir / EVENTS_FILE, event.model_dump_json(by_alias=True) + "\n")
    except OSError as exc:
        msg = f"cannot write run '{record.run_id}': {exc}"
        raise RunError(msg) from exc


def _replace(path: Path, text: str) -> None:
    temporary = path.with_name(path.name + TEMPORARY_SUFFIX)
    # A leftover file would keep its own permissions, so it is never reused.
    temporary.unlink(missing_ok=True)
    _write(temporary, text, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    temporary.replace(path)
    _sync_directory(path.parent)


def _append(path: Path, text: str) -> None:
    _write(path, text, os.O_WRONLY | os.O_CREAT | os.O_APPEND)


def _write(path: Path, text: str, flags: int) -> None:
    fd = os.open(path, flags, PRIVATE_FILE)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
        handle.flush()
        os.fsync(fd)


def _sync_directory(path: Path) -> None:
    # Without this, a power cut could undo the rename even though the file itself was synced.
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
