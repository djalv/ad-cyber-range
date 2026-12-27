"""The containment probes of a run: small Linux VMs that gate G2 creates, asks and destroys."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from adlab.engine.addressing import get_probe_address

if TYPE_CHECKING:
    from collections.abc import Iterable
    from ipaddress import IPv4Interface

    from adlab.engine.compiler import CompiledVm
    from adlab.models import Node

# Beside the run's own VMs, which start at 1001 and are five at most: 1010 for VLAN 10, and so on.
FIRST_PROBE_ID = 1000


@dataclass(frozen=True)
class Probe:
    """One probe, on the address every segment reserves for it."""

    vlan_id: int
    vm_id: int
    template_vm_id: int
    address: IPv4Interface
    node: str

    @property
    def name(self) -> str:
        """Its host name."""
        return f"probe{self.vlan_id}"


def build_probes(vms: Iterable[CompiledVm], nodes: Iterable[Node]) -> tuple[Probe, ...]:
    """Define a probe per segment of a run, on a node where the segment has a VM.

    Args:
        vms: The run's VMs.
        nodes: The installation's nodes.

    Returns:
        The probes, by VLAN: the client segment's, where a student starts, comes first.
    """
    templates = {node.name: node.probe_template for node in nodes}
    homes = {vm.vlan_id: vm.node for vm in vms}
    return tuple(
        Probe(
            vlan_id=vlan,
            vm_id=FIRST_PROBE_ID + vlan,
            template_vm_id=templates[node],
            address=get_probe_address(vlan),
            node=node,
        )
        for vlan, node in sorted(homes.items())
    )
