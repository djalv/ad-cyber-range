"""Runs configuration playbooks through ansible-runner.

ansible-runner writes every event, and the whole environment, to files. Those hold secrets and no
masking, so they live in a temporary directory that is gone when the playbook ends; what the
operator needs is in the phase's log.
"""

from __future__ import annotations

import importlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Generic, TypeVar

import yaml
from pydantic import BaseModel, TypeAdapter, ValidationError

from adlab.engine.ports import HostActivity, HostIdentity, Pin, ScenarioAnswers
from adlab.engine.runs import INVENTORY_FILE, SECRETS_DIR
from adlab.errors import HostsUnreachableError, ProviderError

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from datetime import datetime
    from types import ModuleType

    from adlab.engine.ports import Log

AnswersT = TypeVar("AnswersT")

PLAYBOOK_TIMEOUT_SECONDS = 3600
STOP_SECONDS = 15  # for ansible-playbook to stop its workers before it is killed
POLL_SECONDS = 1  # how often ansible-runner asks whether to stop while a task says nothing
# The provisioner's credentials come first: a later file replaces a variable they share.
FIRST_SECRETS_FILE = "credentials.yml"
SECRET_VARIABLE = re.compile(r".*(TOKEN|PASSWORD|SECRET|KEY)")
IDENTITY_PLAYBOOK = "gate_identity"
IDENTITY_FILE = "gate-identity.json"  # written by that playbook in the run's directory
IDENTITIES = TypeAdapter(dict[str, HostIdentity])
SCENARIO_FILE = "gate-scenario.json"  # written by a family's own gate playbook, in the same way
SCENARIO_ANSWERS = TypeAdapter(ScenarioAnswers)
ACTIVITY_PLAYBOOK = "activity"
ACTIVITY_FILE = "activity.json"  # written by that playbook, in the same way
ACTIVITIES = TypeAdapter(dict[str, HostActivity])
REQUIREMENTS_FILE = "collections/requirements.yml"
GALAXY_TIMEOUT_SECONDS = 60
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


class _EventData(BaseModel):
    task: str = ""
    host: str = ""
    ignore_errors: bool | None = False
    dark: dict[str, int] = {}
    failures: dict[str, int] = {}


class _Event(BaseModel):
    """What this module reads from an ansible-runner event."""

    event: str = ""
    pid: int | None = None
    stdout: str = ""
    event_data: _EventData = _EventData()


class _Recorder:
    """Copies a playbook's output to the log and remembers why it failed."""

    def __init__(self, log: Log) -> None:
        self._log = log
        self.pid: int | None = None
        self.failure = ""
        self.unreachable: tuple[str, ...] = ()

    def handle(self, document: Mapping[str, object]) -> bool:
        """Handle one event; returning False keeps ansible-runner from writing it to a file."""
        try:
            event = _Event.model_validate(document)
        except ValidationError:
            return False
        self.pid = self.pid or event.pid  # the first event comes before any host says anything
        if event.stdout:
            self._log.write(event.stdout)
        data = event.event_data
        if event.event == "runner_on_failed" and not data.ignore_errors:
            # Never the module's own message: it may quote a value the task was given.
            self.failure = f"task '{data.task}' on {data.host}"
        if event.event == "playbook_on_stats" and not data.failures:
            self.unreachable = tuple(sorted(data.dark))
        return False


class _Stopper:
    """Decides when a playbook must end: the operator stopped it, or it takes too long.

    ansible-runner kills only ansible-playbook's process group, but each of its workers has a
    session of its own (ansible-core 2.19) and would go on changing its host. ansible-playbook
    stops them itself when it is asked to end, so it is asked first.
    """

    def __init__(self, recorder: _Recorder, interrupted: threading.Event) -> None:
        self._recorder = recorder
        self._interrupted = interrupted
        self._deadline = time.monotonic() + PLAYBOOK_TIMEOUT_SECONDS
        self._asked_at: float | None = None
        self.timed_out = False

    def must_kill(self) -> bool:
        """Tell ansible-runner whether to kill the playbook; ask it to end first."""
        self.timed_out = self.timed_out or time.monotonic() > self._deadline
        if not self.timed_out and not self._interrupted.is_set():
            return False
        if self._asked_at is None:
            if self._recorder.pid is None or not _is_own_child(self._recorder.pid):
                return True  # nothing has run yet, so there are no workers
            self._asked_at = time.monotonic()
            os.kill(self._recorder.pid, signal.SIGTERM)
        return time.monotonic() - self._asked_at > STOP_SECONDS


class _Requirement(BaseModel):
    name: str
    version: str = "any version"


class _Requirements(BaseModel):
    collections: list[_Requirement]


class _Collection(BaseModel):
    version: str


COLLECTIONS = TypeAdapter(dict[str, dict[str, _Collection]])  # by the path they are in


@dataclass(frozen=True)
class _GatePlaybook(Generic[AnswersT]):
    """A playbook that only asks: the file it writes in the run's directory, and what is in it."""

    name: str
    file: str
    answers: TypeAdapter[AnswersT]


class AnsibleConfigurator:
    """Applies the playbooks of one Ansible project.

    Attributes:
        project_dir: Directory with ``ansible.cfg`` and ``playbooks/``.
    """

    def __init__(self, project_dir: Path) -> None:
        self.project_dir = project_dir

    def run_playbook(
        self, playbook: str, run_dir: Path, variables: Mapping[str, str], log: Log
    ) -> None:
        """Run one playbook with the run's inventory and secrets.

        Args:
            playbook: The playbook's name, without ``.yml``.
            run_dir: The run's directory.
            variables: Extra variables; never a secret, since they show in the process list.
            log: Where Ansible's output goes.

        Raises:
            HostsUnreachableError: If hosts did not answer and nothing else failed.
            ProviderError: If Ansible is missing or the playbook fails.
            KeyboardInterrupt: If the operator stopped it.
        """
        runner = _load_runner()
        recorder = _Recorder(log)
        with (
            TemporaryDirectory(prefix="ansible-", dir=run_dir) as private_dir,
            _watch_signals() as interrupted,
        ):
            stopper = _Stopper(recorder, interrupted)
            result = runner.run(
                private_data_dir=private_dir,
                project_dir=str(self.project_dir),
                playbook=f"playbooks/{playbook}.yml",
                inventory=str(run_dir / INVENTORY_FILE),
                cmdline=shlex.join(_build_options(run_dir, variables)),
                envvars=_build_environment(),
                event_handler=recorder.handle,
                cancel_callback=stopper.must_kill,
                settings={"pexpect_timeout": POLL_SECONDS},
                quiet=True,
            )
        if interrupted.is_set():
            raise KeyboardInterrupt
        if stopper.timed_out:
            msg = f"playbook {playbook} took longer than {PLAYBOOK_TIMEOUT_SECONDS} s"
            raise ProviderError(msg)
        if result.status != "successful":
            raise _build_error(playbook, recorder)

    def collect_identity(self, run_dir: Path, log: Log) -> Mapping[str, HostIdentity]:
        """Ask every host of a run about its domain, changing nothing.

        Args:
            run_dir: The run's directory.
            log: Where Ansible's output goes.

        Returns:
            The answers, by host; one that did not answer is absent.

        Raises:
            ProviderError: If Ansible fails or leaves no usable answers.
        """
        playbook = _GatePlaybook(IDENTITY_PLAYBOOK, IDENTITY_FILE, IDENTITIES)
        return self._collect(playbook, run_dir, {}, log)

    def collect_answers(
        self, playbook: str, run_dir: Path, variables: Mapping[str, str], log: Log
    ) -> ScenarioAnswers:
        """Run a family's own checks, which change nothing.

        Args:
            playbook: The family's gate playbook, without ``.yml``.
            run_dir: The run's directory.
            variables: Extra variables; never a secret.
            log: Where Ansible's output goes.

        Returns:
            What the checks concluded.

        Raises:
            ProviderError: If Ansible fails or leaves no usable answers.
        """
        gate = _GatePlaybook(playbook, SCENARIO_FILE, SCENARIO_ANSWERS)
        return self._collect(gate, run_dir, variables, log)

    def collect_activity(
        self, run_dir: Path, opened_at: datetime, closed_at: datetime, log: Log
    ) -> Mapping[str, HostActivity]:
        """Ask every host of a run what happened in a window, changing nothing.

        Args:
            run_dir: The run's directory.
            opened_at: When the window opened.
            closed_at: When it closed.
            log: Where Ansible's output goes.

        Returns:
            What each host says; one that did not answer is absent.

        Raises:
            ProviderError: If Ansible fails or leaves no usable answers.
        """
        playbook = _GatePlaybook(ACTIVITY_PLAYBOOK, ACTIVITY_FILE, ACTIVITIES)
        variables = {
            "adlab_opened_at": _format_event_time(opened_at),
            "adlab_closed_at": _format_event_time(closed_at),
        }
        return self._collect(playbook, run_dir, variables, log)

    def _collect(
        self, gate: _GatePlaybook[AnswersT], run_dir: Path, variables: Mapping[str, str], log: Log
    ) -> AnswersT:
        answers = run_dir / gate.file
        answers.unlink(missing_ok=True)  # never judge what an earlier gate collected
        try:
            self.run_playbook(gate.name, run_dir, variables, log)
            return gate.answers.validate_json(answers.read_bytes())
        except OSError as exc:
            msg = f"playbook {gate.name} wrote no answers"
            raise ProviderError(msg) from exc
        except ValidationError as exc:
            msg = f"playbook {gate.name} wrote unusable answers"
            raise ProviderError(msg) from exc
        finally:
            answers.unlink(missing_ok=True)

    def list_pins(self) -> tuple[Pin, ...]:
        """Compare the collections the project requires with the ones Ansible loads.

        Returns:
            One pin per required collection.

        Raises:
            ProviderError: If either list cannot be read.
        """
        path = self.project_dir / REQUIREMENTS_FILE
        try:
            required = _Requirements.model_validate(yaml.safe_load(path.read_bytes())).collections
            result = subprocess.run(
                ["ansible-galaxy", "collection", "list", "--format", "json"],  # noqa: S607  # from PATH, like ansible-playbook
                cwd=self.project_dir,  # ansible.cfg lives there
                capture_output=True,
                check=True,
                timeout=GALAXY_TIMEOUT_SECONDS,
            )
            listed = COLLECTIONS.validate_json(result.stdout)
        except (OSError, ValueError, yaml.YAMLError, subprocess.SubprocessError) as exc:
            msg = f"cannot compare the installed collections with {path}"
            raise ProviderError(msg) from exc
        installed: dict[str, _Collection] = {}
        for found in listed.values():  # in the order Ansible searches
            installed = {**found, **installed}
        return tuple(
            Pin(r.name, r.version, installed[r.name].version if r.name in installed else None)
            for r in required
        )


def _format_event_time(moment: datetime) -> str:
    """Write a moment as Windows' event queries compare it: in UTC, to the millisecond."""
    text = moment.astimezone(UTC).isoformat(timespec="milliseconds")
    return text.replace("+00:00", "Z")


def _load_runner() -> ModuleType:
    if shutil.which("ansible-playbook") is None:
        msg = "ansible-playbook is not on PATH; deploy from the controller"
        raise ProviderError(msg)
    try:
        return importlib.import_module("ansible_runner")
    except ImportError as exc:
        msg = "ansible-runner is not installed: pip install 'adlab[runner]'"
        raise ProviderError(msg) from exc


def _is_own_child(pid: int) -> bool:
    # The number comes from Ansible's output, which also quotes the lab's hosts. A child of this
    # process keeps its number until it is waited for, so it cannot be another program's by now.
    try:
        status = Path(f"/proc/{pid}/status").read_text(encoding="utf-8")
    except OSError:
        return False
    return f"\nPPid:\t{os.getpid()}\n" in status


def _build_options(run_dir: Path, variables: Mapping[str, str]) -> list[str]:
    files = sorted(
        (run_dir / SECRETS_DIR).glob("*.yml"), key=lambda f: (f.name != FIRST_SECRETS_FILE, f)
    )
    values = [*(f"@{path}" for path in files), json.dumps(dict(variables))]
    return [option for value in values for option in ("-e", value)]


def _build_environment() -> dict[str, str]:
    # ansible-runner always passes the whole environment on; it can be overridden, not reduced.
    blanked = dict.fromkeys((name for name in os.environ if SECRET_VARIABLE.fullmatch(name)), "")
    return {**blanked, "ANSIBLE_NOCOLOR": "1"}


def _build_error(playbook: str, recorder: _Recorder) -> ProviderError:
    if recorder.unreachable:
        return HostsUnreachableError(f"no answer from {', '.join(recorder.unreachable)}")
    reason = f": {recorder.failure}" if recorder.failure else ""
    return ProviderError(f"playbook {playbook} failed{reason}")


@contextmanager
def _watch_signals() -> Iterator[threading.Event]:
    """Turn the signals that stop adlab into an event ansible-runner checks between outputs.

    An exception raised inside ansible-runner would leave the playbook running on its own.
    """
    interrupted = threading.Event()
    previous = {number: signal.getsignal(number) for number in STOP_SIGNALS}
    for number in STOP_SIGNALS:
        signal.signal(number, lambda *_: interrupted.set())
    try:
        yield interrupted
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
