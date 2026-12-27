"""Scenario compiler: manifest + family + installation -> one run, ready to provision (spec §4).

The result is deterministic: the same inputs always give the same names, addresses and sizes.
Secrets are not part of it; they are generated per run, independently of the seed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING

from adlab.engine.addressing import SEGMENT_VLANS, pick_address
from adlab.engine.capacity import MIB_PER_GIB, NodeLoad, available_mb
from adlab.engine.naming import domain_name
from adlab.engine.probes import build_probes
from adlab.errors import CapacityError, CompileError
from adlab.models import Placement
from adlab.models.family import DOMAIN_CONTROLLER_ROLE

if TYPE_CHECKING:
    from collections.abc import Iterable
    from ipaddress import IPv4Address, IPv4Interface

    from adlab.engine.probes import Probe
    from adlab.models import (
        FamilyDefinition,
        ImageTemplate,
        Installation,
        Node,
        ProtectedHost,
        ScenarioManifest,
        Segment,
    )

FIRST_VM_ID = 1001  # scenario VMs start at 1000 (docs/network-plan.md)

# The timed deployment of docs/capacity.md (plan day 35): one domain controller, two members and
# 25 users took 31 minutes; each user adds about 6 seconds and each member about 3 minutes.
MEASURED_TIME = timedelta(minutes=31)
MEASURED_USERS = 25
MEASURED_MEMBERS = 2
TIME_PER_USER = timedelta(seconds=6)
TIME_PER_MEMBER = timedelta(minutes=3)


@dataclass(frozen=True)
class CompiledVm:
    """One VM of a run, with everything Terraform needs to create it."""

    name: str
    role: str
    vm_id: int
    template: ImageTemplate
    template_vm_id: int
    segment: Segment
    address: IPv4Interface
    cores: int
    memory_mb: int
    disk_gb: int
    node: str

    @property
    def vlan_id(self) -> int:
        """VLAN of the VM's segment."""
        return SEGMENT_VLANS[self.segment]


@dataclass(frozen=True)
class CompiledRun:
    """A run ready to provision.

    Attributes:
        dns_servers: The run's domain controllers, which every VM uses as name servers.
        loads: RAM the run takes from each node it uses.
        estimated_time: From nothing to a configured domain.
        probes: The containment probes of its segments, which exist only while gate G2 runs.
        protected: The machines outside the lab that it must never reach.
    """

    run_id: str
    scenario: str
    revision: int
    dns_domain: str
    dns_servers: tuple[IPv4Address, ...]
    vms: tuple[CompiledVm, ...]
    loads: tuple[NodeLoad, ...]
    estimated_time: timedelta
    probes: tuple[Probe, ...]
    protected: tuple[ProtectedHost, ...]


def compile_run(
    run_id: str,
    manifest: ScenarioManifest,
    family: FamilyDefinition,
    installation: Installation,
    placement: Placement = Placement.single,
) -> CompiledRun:
    """Compile a scenario into a run that fits the installation.

    Args:
        run_id: Identifier of the run.
        manifest: The scenario manifest: its seed decides names and addresses.
        family: The scenario's family definition: its machines and segments.
        installation: Where the run will live.
        placement: How the VMs are spread; only ``single`` is supported.

    Returns:
        The compiled run.

    Raises:
        CapacityError: If a node lacks the RAM for its VMs.
        CompileError: If the inputs do not match each other or cannot be placed.
    """
    _require_consistency(manifest, family)
    if placement is not Placement.single:
        # One Proxmox installation and one node until ADR-0024 is accepted (plan day 92).
        msg = f"placement '{placement.value}' is not supported yet; use 'single'"
        raise CompileError(msg)
    nodes = installation.resources.nodes
    vms = _build_vms(manifest.seed, family, nodes[0])
    loads = _node_loads(vms, nodes)
    _require_capacity(loads)
    controllers = [vm for vm in vms if vm.role == DOMAIN_CONTROLLER_ROLE]
    return CompiledRun(
        run_id=run_id,
        scenario=manifest.scenario,
        revision=manifest.revision,
        dns_domain=domain_name(manifest.seed),
        dns_servers=tuple(vm.address.ip for vm in controllers),
        vms=vms,
        loads=loads,
        estimated_time=_estimate_time(
            users=manifest.identity.user_count, members=len(vms) - len(controllers)
        ),
        probes=build_probes(vms, nodes),
        protected=installation.network.protected,
    )


def _require_consistency(manifest: ScenarioManifest, family: FamilyDefinition) -> None:
    if family.family != manifest.scenario:
        msg = f"the family definition is {family.family}, the manifest is {manifest.scenario}"
        raise CompileError(msg)
    if len(family.vms) > manifest.topology.vm_budget:
        msg = (
            f"{family.family} has {len(family.vms)} VMs, over the manifest's budget of "
            f"{manifest.topology.vm_budget}"
        )
        raise CompileError(msg)


def _build_vms(seed: int, family: FamilyDefinition, node: Node) -> tuple[CompiledVm, ...]:
    vms: list[CompiledVm] = []
    for vm_id, (name, vm) in enumerate(family.vms.items(), start=FIRST_VM_ID):
        if vm.template not in node.templates:
            msg = f"node {node.name} has no {vm.template.value} template"
            raise CompileError(msg)
        vms.append(
            CompiledVm(
                name=name,
                role=vm.role,
                vm_id=vm_id,
                template=vm.template,
                template_vm_id=node.templates[vm.template],
                segment=vm.segment,
                address=pick_address(seed, name, vm.segment, {other.address for other in vms}),
                cores=vm.cpu,
                memory_mb=int(vm.memory_gb * MIB_PER_GIB),
                disk_gb=vm.disk_gb,
                node=node.name,
            )
        )
    return tuple(vms)


def _node_loads(vms: Iterable[CompiledVm], nodes: Iterable[Node]) -> tuple[NodeLoad, ...]:
    needed: dict[str, int] = {}
    for vm in vms:
        needed[vm.node] = needed.get(vm.node, 0) + vm.memory_mb
    return tuple(
        NodeLoad(node.name, needed[node.name], available_mb(node))
        for node in nodes
        if node.name in needed
    )


def _require_capacity(loads: Iterable[NodeLoad]) -> None:
    problems = [
        f"{load.node} needs {load.needed_mb} MiB and has {load.available_mb}: "
        f"{load.missing_mb} MiB short"
        for load in loads
        if load.missing_mb
    ]
    if problems:
        msg = "not enough RAM: " + "; ".join(problems)
        raise CapacityError(msg)


def _estimate_time(users: int, members: int) -> timedelta:
    return (
        MEASURED_TIME
        + (users - MEASURED_USERS) * TIME_PER_USER
        + (members - MEASURED_MEMBERS) * TIME_PER_MEMBER
    )
