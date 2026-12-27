"""Use case: propose an installation from the host it finds (the wizard's steps 1 to 5, spec §13.6).

Each step takes what was discovered, and returns its checks with what it would choose. Nothing is
proposed for what was not found: the operator has to say it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar
from urllib.parse import urlsplit

from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.capacity import MIB_PER_GIB
from adlab.errors import ProviderError
from adlab.networking.controller import Controller
from adlab.preflight import Check, Verdict
from adlab.preflight.host import (
    check_address_plan,
    check_clock,
    check_cpu,
    check_lab_bridge,
    check_lab_storage,
    check_node,
    check_node_memory,
    check_pool,
    check_proxmox_version,
    check_releases,
    check_topology,
    find_releases,
)
from adlab.preflight.platform import (
    PROBE_IMAGE,
    TESTED_TOOLS,
    Finding,
    check_tools,
    check_tunnel,
)
from adlab.providers.proxmox import build_api
from adlab.service.checks import (
    ACCOUNT_GUIDE,
    IMAGES_GUIDE,
    TOOLS_GUIDE,
    TUNNEL_GUIDE,
    ask,
)
from adlab.service.configuration import STUDENT_TUNNEL, ProtectedMachine

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from ipaddress import IPv4Address

    from adlab.engine.ports import ControllerSurvey, HostDiscovery, HostFacts, HostNode

HOST_GUIDE = "see docs/guides/proxmox-host.md"
NETWORK_GUIDE = "see docs/network-plan.md"
# A name in the installation file, and the port that shows whether it can be reached.
ROUTER, HYPERVISOR = ("home router", 80), ("hypervisor", 8006)
CONTROLLER, GATEWAY = ("controller", 22), ("gateway WAN", 443)

T_co = TypeVar("T_co", covariant=True)


@dataclass(frozen=True)
class Step(Generic[T_co]):
    """One step of the wizard.

    Attributes:
        choice: What it would choose; ``None`` if nothing fits.
    """

    name: str
    checks: tuple[Check, ...]
    choice: T_co | None


@dataclass(frozen=True)
class Resources:
    """What a node offers the runs.

    Attributes:
        ram_gb: The memory its system sees; ``None`` if nobody can tell.
        releases: The VM ID of each image's newest release, the containment probe's included.
    """

    ram_gb: float | None
    releases: Mapping[str, int]


@dataclass(frozen=True)
class Proposal:
    """The answers of ``adlab init``, as far as they were found."""

    steps: tuple[Step[object], ...]
    endpoint: str
    node: str | None
    ram_gb: float | None
    templates: Mapping[str, int]
    probe_template: int | None
    protected: tuple[ProtectedMachine, ...]


def propose_installation(
    discovery: HostDiscovery | None = None, controller: ControllerSurvey | None = None
) -> Proposal:
    """Discover the host the credentials belong to and propose an installation on it.

    Args:
        discovery: What describes the host; the one the environment names if ``None``.
        controller: What describes this machine.

    Returns:
        The five steps, and the values they agree on.

    Raises:
        ProviderError: If there are no credentials, or the host does not answer them.
    """
    host = (discovery or ProxmoxDiscovery(build_api())).describe_host()
    controller = controller or Controller()
    provider = choose_provider(host)
    node = choose_node(host, controller)
    resources = choose_resources(host, node.choice)
    network = choose_network(host, node.choice, controller)
    releases = dict(resources.choice.releases) if resources.choice else {}
    probe = releases.pop(PROBE_IMAGE, None)
    return Proposal(
        steps=(provider, node, resources, network, choose_access(controller)),
        endpoint=host.endpoint,
        node=node.choice.name if node.choice else None,
        ram_gb=resources.choice.ram_gb if resources.choice else None,
        templates=releases,
        probe_template=probe,
        protected=network.choice or (),
    )


def choose_provider(host: HostFacts) -> Step[str]:
    """Step 1: the provider and its topology.

    Args:
        host: What was discovered.

    Returns:
        The step; the choice is the topology.
    """
    topology = ask("topology", HOST_GUIDE, lambda: check_topology(host.nodes))
    version = ask("proxmox version", TOOLS_GUIDE, lambda: check_proxmox_version(host.version))
    is_supported = topology.verdict is Verdict.PASS
    return Step("provider", (version, topology), "standalone" if is_supported else None)


def choose_node(host: HostFacts, controller: ControllerSurvey) -> Step[HostNode]:
    """Step 2: the node, what is on it and what the controller works with.

    Args:
        host: What was discovered.
        controller: This machine.

    Returns:
        The step; there is no choice among several nodes.
    """
    checks = [
        ask("tools", TOOLS_GUIDE, lambda: check_tools(controller.list_tools(TESTED_TOOLS))),
        ask("pool", ACCOUNT_GUIDE, lambda: check_pool(host.pools)),
    ]
    if len(host.nodes) != 1:
        return Step("discovery", tuple(checks), None)
    node = host.nodes[0]
    checks.append(ask("node", HOST_GUIDE, lambda: check_node(node)))
    if not node.is_online:
        return Step("discovery", tuple(checks), None)
    checks.append(ask("storage", HOST_GUIDE, lambda: check_lab_storage(node)))
    return Step("discovery", tuple(checks), node)


def choose_resources(host: HostFacts, node: HostNode | None) -> Step[Resources]:
    """Step 3: the CPU, the memory and the images.

    Args:
        host: What was discovered.
        node: The node of step 2.

    Returns:
        The step.
    """
    if node is None:
        return Step("resources", (), None)
    releases = find_releases(node, host.templates)
    guide = f"{ACCOUNT_GUIDE}, Reading a node's memory"
    checks = (
        ask("cpu", guide, lambda: check_cpu(node)),
        ask("memory", guide, lambda: check_node_memory(node)),
        ask("templates", IMAGES_GUIDE, lambda: check_releases(releases)),
    )
    # Rounded down: the installation may not declare more than there is.
    ram_gb = node.memory.total_mb * 10 // MIB_PER_GIB / 10 if node.memory else None
    return Step("resources", checks, Resources(ram_gb, releases))


def choose_network(
    host: HostFacts, node: HostNode | None, controller: ControllerSurvey
) -> Step[tuple[ProtectedMachine, ...]]:
    """Step 4: the lab's bridge, the addresses, the names and the time.

    Args:
        host: What was discovered.
        node: The node of step 2.
        controller: This machine.

    Returns:
        The step; the choice is the machines no run may reach, as far as they are known.
    """
    name = urlsplit(host.endpoint).hostname or ""
    machines = (
        (ROUTER, lambda: controller.get_uplink().router),
        (HYPERVISOR, lambda: controller.resolve(name)),
        (CONTROLLER, lambda: controller.get_uplink().address),
        (GATEWAY, controller.get_gateway_address),
    )
    protected = tuple(
        ProtectedMachine(label, address, port)
        for (label, port), find in machines
        if (address := _find(find)) is not None
    )
    addresses = {machine.name: machine.address for machine in protected}

    def check_dns() -> Finding:
        resolvers = ", ".join(controller.list_resolvers()) or "no server"
        return Finding(Verdict.PASS, f"{name} is {controller.resolve(name)}, asking {resolvers}")

    checks = (
        ask("lab bridge", NETWORK_GUIDE, lambda: check_lab_bridge(node.bridges if node else ())),
        ask(
            "address plan",
            NETWORK_GUIDE,
            lambda: check_address_plan(controller.list_routes(), addresses),
        ),
        ask("dns", HOST_GUIDE, check_dns),
        ask("clock", HOST_GUIDE, lambda: check_clock(host.clock_offset_seconds)),
    )
    return Step("network", checks, (*protected, STUDENT_TUNNEL))


def choose_access(controller: ControllerSurvey) -> Step[str]:
    """Step 5: how a student gets in; their identity is asked for by ``adlab vpn export``.

    Args:
        controller: This machine, whose own tunnel shows whether the endpoint answers.

    Returns:
        The step; WireGuard is the only choice.
    """
    tunnel = ask("tunnel", TUNNEL_GUIDE, lambda: check_tunnel(controller.get_handshake_age()))
    return Step("access", (tunnel,), "wireguard")


def _find(question: Callable[[], IPv4Address]) -> IPv4Address | None:
    try:
        return question()
    except ProviderError:
        return None  # the operator is asked
