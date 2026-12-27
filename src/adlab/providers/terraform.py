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

from adlab.engine.ports import BootstrapCredentials, Pin
from adlab.engine.runs import TFVARS_FILE
from adlab.errors import ProviderError

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

    from adlab.engine.ports import Log

STATE_FILE = "terraform.tfstate"
PLAN_FILE = "plan.tfplan"
DATA_DIR = ".terraform"
LOCK_FILE = ".terraform.lock.hcl"
REGISTRY = "registry.terraform.io"
LOCKED_PROVIDER = re.compile(
    rf'^provider "{re.escape(REGISTRY)}/(?P<name>[^"]+)" {{\s+version\s+= "(?P<version>[^"]+)"',
    re.M,
)
TIMEOUT_SECONDS = 1800.0  # three linked clones take seconds; a slow disk may take minutes
VM_TYPE = "proxmox_virtual_environment_vm"
VM_ADDRESS = re.compile(rf'module\.vm\["(?P<name>[^"]+)"\]\.{VM_TYPE}\.this')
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


class _StateResource(BaseModel):
    type: str
    values: dict[str, object] = {}


class _StateModule(BaseModel):
    resources: list[_StateResource] = []
    child_modules: list[_StateModule] = []

    def list_vm_ids(self) -> list[object]:
        own = [r.values.get("vm_id") for r in self.resources if r.type == VM_TYPE]
        return own + [vm_id for module in self.child_modules for vm_id in module.list_vm_ids()]


class _StateValues(BaseModel):
    root_module: _StateModule = _StateModule()


class _State(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)

    values: _StateValues = _StateValues()


class _DefinedVm(BaseModel):
    vm_id: int


class _Definition(BaseModel):
    vms: dict[str, _DefinedVm]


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
        messages = self._plan(run_dir, [], log)
        changes = (message.change for message in messages if message.change)
        rebuilt = (c.resource.addr for c in changes if c.action in REBUILDING_ACTIONS)
        return frozenset(_find_vm_names(rebuilt))

    def plan_destruction(self, run_dir: Path, log: Log) -> None:
        """Plan the removal of everything in a run's state and save the plan.

        Args:
            run_dir: The run's directory, which holds its definition.
            log: Where Terraform's messages go.

        Raises:
            ProviderError: If Terraform is missing or fails.
        """
        self._plan(run_dir, ["-destroy"], log)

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
            Their references; one whose creation failed half-way is there too.

        Raises:
            ProviderError: If Terraform is missing or fails.
        """
        if not (run_dir / STATE_FILE).exists():
            return ()
        try:
            state = _State.model_validate_json(self._capture(run_dir, ["show", "-json"]))
        except ValidationError as exc:
            msg = "cannot read the run's state"
            raise ProviderError(msg) from exc
        return tuple(sorted(f"qemu/{vm_id}" for vm_id in state.values.root_module.list_vm_ids()))

    def list_defined_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the VMs in the run's definition.

        Args:
            run_dir: The run's directory.

        Returns:
            Their references, whether they exist or not.

        Raises:
            ProviderError: If the definition cannot be read.
        """
        try:
            content = (run_dir / TFVARS_FILE).read_bytes()
            definition = _Definition.model_validate_json(content)
        except (OSError, ValidationError) as exc:
            msg = f"cannot read the run's definition, {run_dir / TFVARS_FILE}"
            raise ProviderError(msg) from exc
        return tuple(sorted(f"qemu/{vm.vm_id}" for vm in definition.vms.values()))

    def list_pins(self, run_dir: Path) -> tuple[Pin, ...]:
        """Compare the providers in the lock file with the ones a run was created with.

        Args:
            run_dir: The run's directory.

        Returns:
            One pin per provider.

        Raises:
            ProviderError: If the lock file is missing.
        """
        try:
            lock = (self.stack / LOCK_FILE).read_text(encoding="utf-8")
        except OSError as exc:
            msg = f"cannot read Terraform's lock file, {self.stack / LOCK_FILE}"
            raise ProviderError(msg) from exc
        installed = run_dir / DATA_DIR / "providers" / REGISTRY
        return tuple(
            Pin(match["name"], match["version"], _find_version(installed / match["name"]))
            for match in LOCKED_PROVIDER.finditer(lock)
        )

    def discard_state(self, run_dir: Path) -> None:
        """Delete a destroyed run's state, its backup, the saved plan and the provider data.

        Args:
            run_dir: The run's directory.

        Raises:
            ProviderError: If a file cannot be deleted; the backup still holds passwords.
        """
        try:
            for name in (STATE_FILE, f"{STATE_FILE}.backup", PLAN_FILE):
                (run_dir / name).unlink(missing_ok=True)
            if (run_dir / DATA_DIR).exists():
                shutil.rmtree(run_dir / DATA_DIR)
        except OSError as exc:
            msg = f"cannot delete the run's state in {run_dir}: {exc}"
            raise ProviderError(msg) from exc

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

    def _plan(self, run_dir: Path, options: Sequence[str], log: Log) -> list[_Message]:
        backend = f"-backend-config=path={run_dir / STATE_FILE}"
        self._stream(run_dir, ["init", "-input=false", "-no-color", backend], log)
        files = [f"-var-file={run_dir / TFVARS_FILE}", f"-out={run_dir / PLAN_FILE}"]
        return self._stream(run_dir, ["plan", "-json", "-input=false", *options, *files], log)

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


def _find_version(directory: Path) -> str | None:
    # terraform init leaves one directory per version it installed, and a run is initialized once.
    versions = sorted(path.name for path in directory.glob("*"))
    return versions[-1] if versions else None


def _environment(run_dir: Path) -> dict[str, str]:
    cache = Path.home() / ".cache/terraform-plugins"
    cache.mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "TF_DATA_DIR": str(run_dir / DATA_DIR),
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
