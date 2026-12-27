"""What a run's operations need from the infrastructure; the service injects the adapters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence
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


@dataclass(frozen=True)
class InventoryItem:
    """One thing that exists at the provider.

    Attributes:
        ref: Provider reference, e.g. ``qemu/1001`` or ``local-lvm:vm-1001-disk-0``.
        owner: Reference of the VM it belongs to; its own for a VM.
        tags: Its tags; a disk has none.
    """

    ref: str
    owner: str
    tags: frozenset[str]


@dataclass(frozen=True)
class Inventory:
    """What exists at the provider, and what the engine is not allowed to see there.

    Attributes:
        unseen_disks: References of the VMs that are gone and whose left-over disks, if there are
            any, the provider would not list.
    """

    items: tuple[InventoryItem, ...]
    unseen_disks: tuple[str, ...] = ()


class Log(Protocol):
    """Where an adapter writes what its tool says; it masks the run's secrets."""

    def write(self, text: str) -> None:
        """Append one or more whole lines."""


class Provisioner(Protocol):
    """Creates and destroys a run's VMs, from the definition in the run's directory.

    A VM is named by its provider reference, e.g. ``qemu/1001``.
    """

    def plan(self, run_dir: Path, log: Log) -> frozenset[str]:
        """Plan the run and return the names of the VMs that would be created or destroyed."""

    def plan_destruction(self, run_dir: Path, log: Log) -> None:
        """Plan the removal of everything in the run's state."""

    def apply(self, run_dir: Path, log: Log) -> None:
        """Apply the plan saved last."""

    def list_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the VMs in the run's state, half-created ones included."""

    def list_defined_vms(self, run_dir: Path) -> tuple[str, ...]:
        """List the VMs in the run's definition, created or not."""

    def take_inventory(self, vms: Collection[str]) -> Inventory:
        """List what exists: every VM, whatever took the ids of ``vms``, and VM-less disks."""

    def discard_state(self, run_dir: Path) -> None:
        """Delete what the provisioner keeps of a destroyed run; it may hold its passwords."""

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
