"""What the platform must be before a run is built on it: the rules of ``adlab doctor``.

Pure rules over what the adapters read. A fact nobody could read never gets here: the service makes
it UNKNOWN, which blocks like FAIL.
"""

from __future__ import annotations

import re
from datetime import timedelta
from ipaddress import IPv4Network
from typing import TYPE_CHECKING, NamedTuple

from adlab.engine.capacity import MIB_PER_GIB, available_mb
from adlab.models.installation import RUN_POOL
from adlab.preflight import Verdict

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from datetime import datetime

    from adlab.engine.ports import ApiFacts, NodeMemory, Route, StorageSpace, TemplateFacts
    from adlab.models.installation import Node, Target

CERTIFICATE_NOTICE = timedelta(days=21)
# docs/guides/proxmox-automation-account.md: the role on the pool, and nothing on / or the nodes.
POOL_PATH = "/pool/adlab"
BRIDGE_PATH = "/sdn/zones/localnetwork/vmbr1"
POOL_RIGHTS = frozenset(
    {
        "Pool.Audit",
        "VM.Allocate",
        "VM.Audit",
        "VM.Clone",
        "VM.Config.CDROM",
        "VM.Config.CPU",
        "VM.Config.Cloudinit",
        "VM.Config.Disk",
        "VM.Config.HWType",
        "VM.Config.Memory",
        "VM.Config.Network",
        "VM.Config.Options",
        "VM.GuestAgent.Audit",
        "VM.PowerMgmt",
    }
)
STORAGE_RIGHTS = frozenset({"Datastore.AllocateSpace", "Datastore.Audit"})
BRIDGE_RIGHTS = frozenset({"SDN.Use"})
MEMORY_TOLERANCE_GB = 0.1  # the installation file rounds what the node's system sees
PROBE_IMAGE = "probe-debian"
# docs/support-matrix.md; of the ones without a version only their presence matters.
TESTED_TOOLS = {
    "terraform": "1.9.5",
    "ansible-playbook": "2.22.0",
    "age": "1.2.1",
    "wg": "1.0.20210914",
    "ssh": "",
    "ssh-keygen": "",
}
TUNNEL_INTERFACE = "wg-adlab"
TUNNEL_NETWORK = IPv4Network("10.220.0.0/24")  # docs/network-plan.md
# WireGuard renews the handshake every 2 minutes and gives up on a silent peer after 3.
MAX_HANDSHAKE_AGE_SECONDS = 180


class Finding(NamedTuple):
    """What a rule concluded, and why: one line without secrets."""

    verdict: Verdict
    detail: str


def check_api(target: Target, api: ApiFacts, now: datetime) -> Finding:
    """Judge the provider's API: the declared one, with a certificate that lasts.

    Args:
        target: The target the installation file declares.
        api: The API the engine's credentials reach; the adapter verified its certificate.
        now: The time.

    Returns:
        The verdict.
    """
    if api.endpoint != target.endpoint:
        detail = f"the credentials are for {api.endpoint}, the installation is on {target.endpoint}"
        return Finding(Verdict.FAIL, detail)
    end = f"{api.certificate_end:%Y-%m-%d}"
    if api.certificate_end - now < CERTIFICATE_NOTICE:
        return Finding(Verdict.WARN, f"Proxmox VE {api.version}, certificate expires on {end}")
    return Finding(Verdict.PASS, f"Proxmox VE {api.version}, certificate valid until {end}")


def check_rights(target: Target, rights: Mapping[str, Collection[str]]) -> Finding:
    """Judge what the engine's credentials may do: everything it needs, and nothing else.

    Args:
        target: The target the installation file declares.
        rights: The privileges held, by path.

    Returns:
        The verdict.
    """
    needed = {
        POOL_PATH: POOL_RIGHTS,
        f"/storage/{target.storage}": STORAGE_RIGHTS,
        BRIDGE_PATH: BRIDGE_RIGHTS,
    }
    missing = [
        f"{right} on {path}"
        for path, wanted in needed.items()
        for right in sorted(wanted - set(rights.get(path, ())))
    ]
    if missing:
        return Finding(Verdict.FAIL, f"missing: {', '.join(missing)}")
    extra = [
        f"{right} on {path}"
        for path, held in sorted(rights.items())
        for right in sorted(set(held) - _get_allowed_rights(path, target, needed))
    ]
    if extra:
        return Finding(Verdict.WARN, f"more than it needs: {', '.join(extra)}")
    return Finding(Verdict.PASS, f"what the engine needs on {', '.join(needed)}, and no more")


def check_memory(node: Node, memory: NodeMemory) -> Finding:
    """Judge a node's memory against what the installation file says of it.

    Args:
        node: The node, as declared.
        memory: What it has.

    Returns:
        The verdict.
    """
    total, available = memory.total_mb / MIB_PER_GIB, memory.available_mb / MIB_PER_GIB
    if node.ram_gb > total + MEMORY_TOLERANCE_GB:
        detail = f"the installation declares {node.ram_gb:g} GiB and the node has {total:.1f}"
        return Finding(Verdict.FAIL, detail)
    budget = available_mb(node)
    if memory.available_mb < budget:
        detail = f"{available:.1f} GiB available; a run may take {budget / MIB_PER_GIB:.1f}"
        return Finding(Verdict.WARN, detail)
    return Finding(Verdict.PASS, f"{available:.1f} of {total:.1f} GiB available")


def check_storage(target: Target, space: StorageSpace | None, min_free_percent: int) -> Finding:
    """Judge the storage of the templates and of the runs' disks.

    Args:
        target: The target the installation file declares.
        space: What the storage has; ``None`` if there is none.
        min_free_percent: What a run must leave free.

    Returns:
        The verdict.
    """
    if space is None or not space.accepts_disks:
        return Finding(Verdict.FAIL, f"{target.storage} is not an active storage for VM disks")
    share = space.free_gb / space.total_gb
    if share * 100 < min_free_percent:
        detail = f"{target.storage} has {share:.0%} free; keep {min_free_percent}% at least"
        return Finding(Verdict.WARN, detail)
    detail = f"{target.storage} has {space.free_gb:.1f} of {space.total_gb:.1f} GiB free"
    return Finding(Verdict.PASS, detail)


def check_templates(node: Node, templates: Mapping[int, TemplateFacts]) -> Finding:
    """Judge a node's templates: the declared ids exist there, as releases of the right image.

    Args:
        node: The node, as declared.
        templates: The templates that exist, by VM ID.

    Returns:
        The verdict.
    """
    images = {image.value: vm_id for image, vm_id in node.templates.items()}
    names, problems = [], []
    for image, vm_id in {**images, PROBE_IMAGE: node.probe_template}.items():
        template = templates.get(vm_id)
        if template is None or template.node != node.name:
            problems.append(f"{vm_id} ({image}) is not a template on {node.name}")
        elif not re.fullmatch(rf"tpl-{image}-r\d{{3}}", template.name):
            problems.append(f"{vm_id} is {template.name}, not a release of {image}")
        else:
            names.append(f"{template.name} ({vm_id})")
    if problems:
        return Finding(Verdict.FAIL, "; ".join(problems))
    return Finding(Verdict.PASS, ", ".join(names))


def check_gateway(open_ways: Collection[str]) -> Finding:
    """Describe the gateway, which answered; what is open depends on the run there is.

    Args:
        open_ways: The ways into the lab that are open.

    Returns:
        The verdict.
    """
    state = f"open now: {', '.join(open_ways)}" if open_ways else "no way into the lab is open"
    return Finding(Verdict.PASS, f"answers; {state}")


def check_tunnel(handshake_age: float | None) -> Finding:
    """Judge the controller's own tunnel, which shows that the gateway's endpoint is reachable.

    Args:
        handshake_age: Seconds since the gateway last answered; ``None`` if it never did.

    Returns:
        The verdict.
    """
    if handshake_age is None:
        return Finding(Verdict.FAIL, "the gateway never answered")
    answered = f"the gateway answered {handshake_age:.0f} s ago"
    is_up = handshake_age <= MAX_HANDSHAKE_AGE_SECONDS
    return Finding(Verdict.PASS if is_up else Verdict.FAIL, answered)


def check_routes(routes: Collection[Route]) -> Finding:
    """Judge the controller's routes: the lab only through the tunnel, and no overlap.

    Args:
        routes: Its routes.

    Returns:
        The verdict.
    """
    lab = IPv4Network(RUN_POOL)
    inside = [route for route in routes if route.interface == TUNNEL_INTERFACE]
    conflicts = find_route_conflicts(routes)
    if conflicts:
        return Finding(Verdict.FAIL, "; ".join(conflicts))
    segments = [str(route.network) for route in inside if route.network.subnet_of(lab)]
    if not segments:
        detail = f"no route sends the lab's traffic into {TUNNEL_INTERFACE}"
        return Finding(Verdict.FAIL, detail)
    return Finding(Verdict.PASS, f"{', '.join(segments)} only through {TUNNEL_INTERFACE}")


def find_route_conflicts(routes: Collection[Route]) -> tuple[str, ...]:
    """Look for routes that take the traffic of the lab or of the VPN elsewhere.

    Args:
        routes: The controller's routes.

    Returns:
        One line for each.
    """
    lab = IPv4Network(RUN_POOL)
    return tuple(
        f"{route.network} goes out {route.interface}, and overlaps {lab} or {TUNNEL_NETWORK}"
        for route in routes
        if route.interface != TUNNEL_INTERFACE
        and route.network.prefixlen > 0  # the default route gives way to any other
        and (route.network.overlaps(lab) or route.network.overlaps(TUNNEL_NETWORK))
    )


def check_tools(tools: Mapping[str, str | None]) -> Finding:
    """Judge the controller's tools against the versions the lab was tested with.

    Args:
        tools: Each tool's version: empty if it does not say, ``None`` if it is not installed.

    Returns:
        The verdict: another version may well work.
    """
    missing = [name for name in TESTED_TOOLS if tools.get(name) is None]
    if missing:
        return Finding(Verdict.FAIL, f"missing: {', '.join(missing)}")
    others = [
        f"{name} {tools[name] or 'of an unknown version'} (tested with {tested})"
        for name, tested in TESTED_TOOLS.items()
        if tested and tools[name] != tested
    ]
    if others:
        return Finding(Verdict.WARN, ", ".join(others))
    versions = [f"{name} {version}" for name, version in tools.items() if version]
    return Finding(Verdict.PASS, ", ".join(versions))


def _get_allowed_rights(
    path: str, target: Target, needed: Mapping[str, frozenset[str]]
) -> frozenset[str]:
    if path == BRIDGE_PATH:
        return BRIDGE_RIGHTS | {"SDN.Audit"}
    if path == f"/nodes/{target.node}":
        return frozenset({"Sys.Audit"})  # to read the node's memory
    if path.startswith("/vms/"):
        return POOL_RIGHTS  # a guest has the pool's, and AdlabDiskAudit is one of them
    return needed.get(path, frozenset())
