"""Drives Terraform for one run at a time, as ``terraform/stacks/run/run.sh`` does by hand.

Each run keeps its state, provider data and saved plan in its own directory, outside the
repository. Commands speak JSON (``-json``), so what they did is read, not guessed from prose.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import IO, TYPE_CHECKING

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from adlab.engine.ports import BootstrapCredentials
from adlab.engine.runs import TFVARS_FILE
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from adlab.engine.ports import Log

STATE_FILE = "terraform.tfstate"
PLAN_FILE = "plan.tfplan"
TIMEOUT_SECONDS = 1800.0  # three linked clones take seconds; a slow disk may take minutes
VM_ADDRESS = re.compile(r'module\.vm\["(?P<name>[^"]+)"\]\.proxmox_virtual_environment_vm\.this')
# An update keeps the VM: starting one that a host reboot left stopped is an update.
REBUILDING_ACTIONS = frozenset({"create", "replace", "delete"})


class _Resource(BaseModel):
    addr: str


class _Change(BaseModel):
    resource: _Resource
    action: str


class _Diagnostic(BaseModel):
    severity: str
    summary: str
    detail: str = ""


class _Message(BaseModel):
    """One line of Terraform's machine-readable output; fields not used here are ignored."""

    text: str = Field(alias="@message")
    change: _Change | None = None
    diagnostic: _Diagnostic | None = None


class _Passwords(BaseModel):
    value: dict[str, str]


class _Password(BaseModel):
    value: str


class _Outputs(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    bootstrap_passwords: _Passwords
    dsrm_password: _Password


class Terraform:
    """The Terraform stack that creates a run's VMs.

    Attributes:
        stack: Directory of the root module.
    """

    def __init__(self, stack: Path) -> None:
        self.stack = stack

    def plan(self, run_dir: Path, log: Log) -> frozenset[str]:
        """Plan a run and save the plan in its directory.

        Args:
            run_dir: The run's directory, which holds its definition.
            log: Where Terraform's messages go.

        Returns:
            The VMs the plan creates, replaces or destroys; not the ones it only updates.

        Raises:
            ProviderError: If Terraform is missing or fails.
        """
        backend = f"-backend-config=path={run_dir / STATE_FILE}"
        self._stream(run_dir, ["init", "-input=false", "-no-color", backend], log)
        messages = self._stream(
            run_dir,
            [
                "plan",
                "-json",
                "-input=false",
                f"-var-file={run_dir / TFVARS_FILE}",
                f"-out={run_dir / PLAN_FILE}",
            ],
            log,
        )
        changes = (message.change for message in messages if message.change)
        rebuilt = (c.resource.addr for c in changes if c.action in REBUILDING_ACTIONS)
        return frozenset(_find_vm_names(rebuilt))

    def apply(self, run_dir: Path, log: Log) -> None:
        """Apply the saved plan, then delete it: it holds the run's secrets.

        Args:
            run_dir: The run's directory.
            log: Where Terraform's messages go.

        Raises:
            ProviderError: If Terraform is missing or fails.
        """
        plan = run_dir / PLAN_FILE
        try:
            self._stream(run_dir, ["apply", "-json", "-input=false", str(plan)], log)
        finally:
            plan.unlink(missing_ok=True)

    def list_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the VMs in the run's state.

        Args:
            run_dir: The run's directory.

        Returns:
            Their names; one whose creation failed half-way is there too.

        Raises:
            ProviderError: If Terraform is missing or fails.
        """
        if not (run_dir / STATE_FILE).exists():
            return ()
        addresses = self._capture(run_dir, ["state", "list"]).splitlines()
        return tuple(sorted(_find_vm_names(addresses)))

    def get_credentials(self, run_dir: Path) -> BootstrapCredentials:
        """Read the passwords the VMs were created with from the run's outputs.

        Args:
            run_dir: The run's directory.

        Returns:
            The passwords.

        Raises:
            ProviderError: If Terraform fails or the outputs lack them.
        """
        try:
            outputs = _Outputs.model_validate_json(self._capture(run_dir, ["output", "-json"]))
        except ValidationError as exc:
            msg = "the run's Terraform outputs do not hold its passwords"
            raise ProviderError(msg) from exc
        return BootstrapCredentials(outputs.bootstrap_passwords.value, outputs.dsrm_password.value)

    def _capture(self, run_dir: Path, arguments: Sequence[str]) -> str:
        """Run a short command and return its output, which is never logged."""
        try:
            result = subprocess.run(  # noqa: S603  # fixed arguments, no shell
                self._command(arguments),
                env=_environment(run_dir),
                capture_output=True,
                text=True,
                check=True,
                timeout=TIMEOUT_SECONDS,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            msg = f"terraform {arguments[0]} failed"
            raise ProviderError(msg) from exc
        return result.stdout

    def _stream(self, run_dir: Path, arguments: Sequence[str], log: Log) -> list[_Message]:
        """Run a command, logging what it says as it says it."""
        messages: list[_Message] = []
        with subprocess.Popen(  # noqa: S603  # fixed arguments, no shell
            self._command(arguments),
            env=_environment(run_dir),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            # Ctrl+C reaches the whole terminal group; a second signal would make terraform quit
            # without saving its state, so only _stopping sends one.
            start_new_session=True,
            umask=0o077,  # the state and the saved plan hold passwords
        ) as process:
            with _stopping(process, log) as output:
                for line in output:
                    message = _parse_message(line)
                    log.write(_render_message(message) if message else line.rstrip("\n"))
                    if message:
                        messages.append(message)
            code = process.wait()
        if code:
            raise ProviderError(_describe_failure(arguments[0], messages))
        return messages

    def _command(self, arguments: Sequence[str]) -> list[str]:
        executable = shutil.which("terraform")
        if executable is None:
            msg = "terraform is not on PATH; deploy from the controller"
            raise ProviderError(msg)
        return [executable, f"-chdir={self.stack}", *arguments]


def _environment(run_dir: Path) -> dict[str, str]:
    cache = Path.home() / ".cache/terraform-plugins"
    cache.mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "TF_DATA_DIR": str(run_dir / ".terraform"),
        "TF_PLUGIN_CACHE_DIR": str(cache),
        "TF_IN_AUTOMATION": "1",
    }


@contextmanager
def _stopping(process: subprocess.Popen[str], log: Log) -> Iterator[IO[str]]:
    """Hand out a process's output; when interrupted or late, let it save its state and stop."""
    if process.stdout is None:
        msg = "the process has no output pipe"
        raise ProviderError(msg)
    timer = threading.Timer(TIMEOUT_SECONDS, process.send_signal, [signal.SIGINT])
    timer.start()
    try:
        yield process.stdout
        timed_out = timer.finished.is_set()
    except KeyboardInterrupt:
        process.send_signal(signal.SIGINT)
        for line in process.stdout:
            log.write(line.rstrip("\n"))
        raise
    finally:
        timer.cancel()
    if timed_out:
        msg = f"terraform took longer than {TIMEOUT_SECONDS / 60:g} min and was stopped"
        raise ProviderError(msg)


def _parse_message(line: str) -> _Message | None:
    try:
        return _Message.model_validate_json(line)
    except ValidationError:
        return None  # init speaks plain text, and so does a crash


def _render_message(message: _Message) -> str:
    detail = message.diagnostic.detail if message.diagnostic else ""
    return f"{message.text}\n{detail}" if detail else message.text


def _describe_failure(command: str, messages: Sequence[_Message]) -> str:
    diagnostics = (message.diagnostic for message in messages if message.diagnostic)
    errors = [diagnostic.summary for diagnostic in diagnostics if diagnostic.severity == "error"]
    return ": ".join([f"terraform {command} failed", *(["; ".join(errors)] if errors else [])])


def _find_vm_names(addresses: Iterable[str]) -> Iterator[str]:
    matches = (VM_ADDRESS.fullmatch(address) for address in addresses)
    return (match["name"] for match in matches if match)
