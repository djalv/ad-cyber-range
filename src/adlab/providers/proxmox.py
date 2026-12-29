"""Runs on a Proxmox host: Terraform creates the VMs, the API finishes their bootstrap."""

from __future__ import annotations

import os
import re
from typing import TYPE_CHECKING

from adlab.engine.ownership import build_run_tag
from adlab.engine.ports import Bridge, InventoryItem, VmFacts
from adlab.errors import ProviderError
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.providers.terraform import Terraform

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence
    from datetime import datetime
    from pathlib import Path

    from adlab.engine.compiler import CompiledVm
    from adlab.engine.ports import Log
    from adlab.providers.proxmox_api import NetworkInterface, VmConfig, VmResource

ENDPOINT_VARIABLE = "PROXMOX_VE_ENDPOINT"  # both are the Terraform provider's own names
TOKEN_VARIABLE = "PROXMOX_VE_API_TOKEN"  # noqa: S105  # a variable's name, not a token
SYSTEM_DISK = "scsi0"
NIC = re.compile(r"net\d+")
SIZE = re.compile(r"(?P<number>\d+)(?P<unit>[KMGT])")
GIB_PER_UNIT = {"K": 1 / 1024**2, "M": 1 / 1024, "G": 1, "T": 1024}
LAB_BRIDGE = "vmbr1"
CLOUD_INIT_PASSWORD = "cipassword"  # noqa: S105  # an option's name, not a password


class ProxmoxProvisioner(Terraform):
    """Creates runs on Proxmox.

    Attributes:
        secrets: Values that must never reach a log.
    """

    def __init__(self, stack: Path, api: ProxmoxApi, secrets: tuple[str, ...] = ()) -> None:
        super().__init__(stack)
        self.secrets = secrets
        self._api = api

    @classmethod
    def from_environment(cls, stack: Path) -> ProxmoxProvisioner:
        """Build the provisioner from the variables the Terraform provider reads.

        Args:
            stack: Directory of the Terraform root module.

        Returns:
            The provisioner.

        Raises:
            ProviderError: If a variable is missing or the endpoint is not HTTPS.
        """
        endpoint, token = (_get_variable(name) for name in (ENDPOINT_VARIABLE, TOKEN_VARIABLE))
        # The token is user@realm!name=secret; an error may quote it whole or only its secret.
        return cls(stack, ProxmoxApi(endpoint, token), (token, token.rpartition("=")[2]))

    def take_inventory(self, vms: Collection[str]) -> tuple[InventoryItem, ...]:
        """List the VMs that exist.

        Proxmox leaves out of its lists, without an error, what the token has no rights on. The
        rights come from the pool, and a VM outside it is not listed, so the ids of the given VMs
        are asked for one by one.

        Args:
            vms: References to look at closely, such as a run's own.

        Returns:
            The VMs.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        seen = {vm.id: _parse_tags(vm.tags) for vm in self._api.list_vms()}
        gone = [ref for ref in vms if ref not in seen]
        hidden = [ref for ref in gone if not self._api.is_vm_id_free(_parse_vm_id(ref))]
        return (
            *(InventoryItem(ref, ref, tags) for ref, tags in seen.items()),
            *(InventoryItem(ref, ref, frozenset()) for ref in hidden),
        )

    def list_unseen_disks(self, vms: Collection[str], since: datetime) -> tuple[str, ...]:
        """List the VMs whose disks may have stayed behind.

        Args:
            vms: References of VMs that are gone.
            since: When their run began; the ids are used again, so what came before says nothing.

        Returns:
            Those that Proxmox does not say it deleted together with their disks.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return tuple(
            ref for ref in vms if not self._api.says_disks_are_gone(_parse_vm_id(ref), since)
        )

    def list_tagged_vms(self, run_id: str) -> tuple[VmFacts, ...]:
        """Describe every VM that carries a run's tag.

        Args:
            run_id: The run's identifier.

        Returns:
            The VMs, with the hardware they are running with.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        return tuple(
            _describe_vm(vm, self._api.get_vm_config(vm.node, vm.vm_id))
            for vm in self._list_own_vms(run_id)
        )

    def get_lab_bridge(self, node: str) -> Bridge | None:
        """Describe the lab's bridge on a node, with the node's interfaces in its VLANs.

        Args:
            node: The node's name.

        Returns:
            The bridge; ``None`` if the token does not see it.

        Raises:
            ProviderError: If the API cannot be reached or refuses.
        """
        interfaces = self._api.list_interfaces(node)
        bridge = next((item for item in interfaces if item.iface == LAB_BRIDGE), None)
        if bridge is None:
            return None
        # An address in one of its VLANs makes the node a neighbour of that segment's VMs.
        vlans = [item for item in interfaces if _is_vlan_of_lab(item)]
        addresses = (address for item in (bridge, *vlans) for address in _list_addresses(item))
        return Bridge(tuple(addresses), tuple((bridge.bridge_ports or "").split()))

    def power_off(self, run_id: str, log: Log) -> None:
        """Stop every VM that carries a run's tag, without asking its guest.

        Args:
            run_id: The run's identifier.
            log: Where progress goes.

        Raises:
            ProviderError: If the VMs cannot be listed, or once every one was tried, if some did
                not stop.
        """
        failures, tasks = [], {}
        for vm in self._list_own_vms(run_id):
            if vm.status == "stopped":
                continue
            try:
                tasks[vm.id] = (vm.node, self._api.stop_vm(vm.node, vm.vm_id))
            except ProviderError as exc:
                failures.append(f"{vm.id}: {exc}")
        for ref, (node, task) in tasks.items():
            try:
                self._api.wait_for_task(node, task)
            except ProviderError as exc:
                failures.append(f"{ref}: {exc}")
            else:
                log.write(f"{ref}: powered off")
        if failures:
            raise ProviderError("; ".join(failures))

    def remove_bootstrap_media(self, run_id: str, vms: Sequence[CompiledVm], log: Log) -> None:
        """Take the cloud-init drive and password out of the VMs, and restart the changed ones.

        The drive holds the first Administrator password in clear text, readable by any user of
        the VM. It cannot be unplugged from a running VM: the change waits for a power cycle.

        Args:
            run_id: The run the VMs belong to.
            vms: The VMs; one that has neither is left alone.
            log: Where progress goes.

        Raises:
            ProviderError: If a VM is not the run's, or still has the drive afterwards.
        """
        media = {vm: _find_bootstrap_options(self._get_own_config(run_id, vm)) for vm in vms}
        pending = {vm: options for vm, options in media.items() if options}
        for vm, options in pending.items():
            log.write(f"{vm.name}: deleting {', '.join(options)}")
            self._api.delete_vm_options(vm.node, vm.vm_id, options)
        tasks = {vm: self._api.reboot_vm(vm.node, vm.vm_id) for vm in pending}
        for vm, task in tasks.items():
            self._api.wait_for_task(vm.node, task)
            if _find_bootstrap_options(self._get_own_config(run_id, vm)):
                msg = f"VM {vm.vm_id} still has its first-boot drive after the restart"
                raise ProviderError(msg)
            log.write(f"{vm.name}: restarted without its first-boot drive")

    def _list_own_vms(self, run_id: str) -> list[VmResource]:
        tag = build_run_tag(run_id)
        vms = (vm for vm in self._api.list_vms() if tag in _parse_tags(vm.tags))
        return sorted(vms, key=lambda vm: vm.vm_id)

    def _get_own_config(self, run_id: str, vm: CompiledVm) -> VmConfig:
        config = self._api.get_vm_config(vm.node, vm.vm_id)
        # Ownership is the run's tag, never the VM's id or name (ADR-0027).
        tag = build_run_tag(run_id)
        if tag not in _parse_tags(str(config.get("tags", ""))):
            msg = f"VM {vm.vm_id} does not carry the tag {tag}; it is not this run's"
            raise ProviderError(msg)
        return config


def build_api() -> ProxmoxApi:
    """Build the API's client from the variables the Terraform provider reads.

    Returns:
        The client.

    Raises:
        ProviderError: If a variable is missing or the endpoint is not HTTPS.
    """
    return ProxmoxApi(_get_variable(ENDPOINT_VARIABLE), _get_variable(TOKEN_VARIABLE))


def _describe_vm(vm: VmResource, config: VmConfig) -> VmFacts:
    nics = sorted(name for name in config if NIC.fullmatch(name))
    return VmFacts(
        ref=vm.id,
        running=vm.status == "running",
        cores=int(config.get("cores", 1)) * int(config.get("sockets", 1)),
        memory_mb=int(config.get("memory", 0)),
        disk_gb=_parse_disk_size(str(config.get(SYSTEM_DISK, ""))),
        networks=tuple(_describe_nic(str(config[name])) for name in nics),
    )


def _is_vlan_of_lab(interface: NetworkInterface) -> bool:
    return interface.vlan_raw_device == LAB_BRIDGE or interface.iface.startswith(f"{LAB_BRIDGE}.")


def _list_addresses(interface: NetworkInterface) -> list[str]:
    # Proxmox gives an address twice: alone, and with its prefix length when it has one.
    found = (interface.cidr or interface.address, interface.cidr6 or interface.address6)
    return [address for address in found if address]


def _describe_nic(value: str) -> str:
    options = _parse_options(value)
    bridge = options.get("bridge", "no bridge")
    return f"{bridge}/{options['tag']}" if "tag" in options else bridge


def _parse_disk_size(value: str) -> float | None:
    match = SIZE.fullmatch(_parse_options(value).get("size", ""))
    return int(match["number"]) * GIB_PER_UNIT[match["unit"]] if match else None


def _parse_options(value: str) -> dict[str, str]:
    """Read ``a=1,b=2``; a part without ``=``, such as a disk's volume, is left out."""
    pairs = (part.partition("=") for part in value.split(","))
    return {name: text for name, separator, text in pairs if separator}


def _parse_vm_id(ref: str) -> int:
    return int(ref.rpartition("/")[2])


def _parse_tags(tags: str | None) -> frozenset[str]:
    return frozenset((tags or "").replace(";", " ").split())


def _get_variable(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        msg = (
            f"{name} is not set; on the controller, load it with: "
            'set -a; . ./.env; set +a; eval "$(adlab-secrets env)"'
        )
        raise ProviderError(msg)
    return value


def _find_bootstrap_options(config: VmConfig) -> list[str]:
    # The drive's volume is always vm-<id>-cloudinit; its slot depends on the template.
    drives = [name for name, value in config.items() if "-cloudinit" in str(value)]
    return [*sorted(drives), *([CLOUD_INIT_PASSWORD] if CLOUD_INIT_PASSWORD in config else [])]
