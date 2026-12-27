"""What a deployment needs from the infrastructure; the service injects the adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from adlab.engine.compiler import CompiledVm


@dataclass(frozen=True)
class BootstrapCredentials:
    """The passwords the provisioner drew for a run; ``repr`` never shows them.

    Attributes:
        passwords: Each VM's first Administrator password, by host name.
        dsrm_password: Directory Services Restore Mode password of the domain controllers.
    """

    passwords: Mapping[str, str] = field(repr=False)
    dsrm_password: str = field(repr=False)


class Log(Protocol):
    """Where an adapter writes what its tool says; it masks the run's secrets."""

    def write(self, text: str) -> None:
        """Append one or more whole lines."""


class Provisioner(Protocol):
    """Creates a run's VMs from the definition in the run's directory."""

    def plan(self, run_dir: Path, log: Log) -> frozenset[str]:
        """Plan the run and return the names of the VMs that would be created or destroyed."""

    def apply(self, run_dir: Path, log: Log) -> None:
        """Apply the plan :meth:`plan` saved."""

    def list_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the names of the VMs the run holds, half-created ones included."""

    def get_credentials(self, run_dir: Path) -> BootstrapCredentials:
        """Read the passwords the VMs were created with."""

    def remove_bootstrap_media(self, run_id: str, vms: Sequence[CompiledVm], log: Log) -> None:
        """Take the first-boot drive, which holds a password, out of the VMs, and restart them."""


class Configurator(Protocol):
    """Applies configuration phases to a run's hosts."""

    def run_playbook(
        self, playbook: str, run_dir: Path, variables: Mapping[str, str], log: Log
    ) -> None:
        """Run one playbook with the run's inventory and secrets.

        Raises ``HostsUnreachableError`` when the only problem is that a host did not answer.
        """
