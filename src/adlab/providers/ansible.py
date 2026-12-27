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
import threading
from contextlib import contextmanager
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from pydantic import BaseModel, ValidationError

from adlab.engine.runs import INVENTORY_FILE, SECRETS_DIR
from adlab.errors import HostsUnreachableError, ProviderError

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping
    from pathlib import Path
    from types import ModuleType

    from adlab.engine.ports import Log

PLAYBOOK_TIMEOUT_SECONDS = 3600
# The provisioner's credentials come first: a later file replaces a variable they share.
FIRST_SECRETS_FILE = "credentials.yml"
SECRET_VARIABLE = re.compile(r".*(TOKEN|PASSWORD|SECRET|KEY)")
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
    stdout: str = ""
    event_data: _EventData = _EventData()


class _Recorder:
    """Copies a playbook's output to the log and remembers why it failed."""

    def __init__(self, log: Log) -> None:
        self._log = log
        self.failure = ""
        self.unreachable: tuple[str, ...] = ()

    def handle(self, document: Mapping[str, object]) -> bool:
        """Handle one event; returning False keeps ansible-runner from writing it to a file."""
        try:
            event = _Event.model_validate(document)
        except ValidationError:
            return False
        if event.stdout:
            self._log.write(event.stdout)
        data = event.event_data
        if event.event == "runner_on_failed" and not data.ignore_errors:
            # Never the module's own message: it may quote a value the task was given.
            self.failure = f"task '{data.task}' on {data.host}"
        if event.event == "playbook_on_stats" and not data.failures:
            self.unreachable = tuple(sorted(data.dark))
        return False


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
            _watch_signals() as stopped,
        ):
            result = runner.run(
                private_data_dir=private_dir,
                project_dir=str(self.project_dir),
                playbook=f"playbooks/{playbook}.yml",
                inventory=str(run_dir / INVENTORY_FILE),
                cmdline=shlex.join(_build_options(run_dir, variables)),
                envvars=_build_environment(),
                event_handler=recorder.handle,
                cancel_callback=stopped.is_set,
                timeout=PLAYBOOK_TIMEOUT_SECONDS,
                quiet=True,
            )
        if stopped.is_set():
            raise KeyboardInterrupt
        if result.status != "successful":
            raise _build_error(playbook, recorder)


def _load_runner() -> ModuleType:
    if shutil.which("ansible-playbook") is None:
        msg = "ansible-playbook is not on PATH; deploy from the controller"
        raise ProviderError(msg)
    try:
        return importlib.import_module("ansible_runner")
    except ImportError as exc:
        msg = "ansible-runner is not installed: pip install 'adlab[runner]'"
        raise ProviderError(msg) from exc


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
    stopped = threading.Event()
    previous = {number: signal.getsignal(number) for number in STOP_SIGNALS}
    for number in STOP_SIGNALS:
        signal.signal(number, lambda *_: stopped.set())
    try:
        yield stopped
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
