"""What a host nobody has configured yet is fit for: the rules of the installer wizard (spec §13.6).

Pure rules over what discovery read. Something the credentials do not see is judged as absent, and
something they may not read as UNKNOWN: neither is ever taken as a yes.
"""

from __future__ import annotations

import re
from ipaddress import IPv4Network
from typing import TYPE_CHECKING

from adlab.engine.capacity import MIB_PER_GIB
from adlab.models.installation import RUN_POOL
from adlab.preflight import Verdict
from adlab.preflight.platform import (
    MINIMUM_PROXMOX,
    PROBE_IMAGE,
    Finding,
    find_route_conflicts,
    is_too_old,
)
from adlab.validation.gates import LAB_BRIDGE

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping
    from ipaddress import IPv4Address

    from adlab.engine.ports import HostBridge, HostNode, Route, TemplateFacts

TESTED_PROXMOX = "9.3"  # docs/support-matrix.md
LAB_POOL = "adlab"
LAB_STORAGE = "local-lvm"  # the only one this version can use
IMAGES = ("ws2022-core", "win11-ent", PROBE_IMAGE)
RELEASE = re.compile(r"tpl-(?P<image>[a-z0-9-]+)-r(?P<revision>\d{3})")
MAX_CLOCK_OFFSET_SECONDS = 5


def check_proxmox_version(version: str) -> Finding:
    """Judge the version of Proxmox VE.

    Args:
        version: The version, e.g. ``9.3.1``.

    Returns:
        The verdict: a later one that was never tested may well work.
    """
    if is_too_old(version):
        return Finding(Verdict.FAIL, f"{version}; the lab needs {MINIMUM_PROXMOX} or later")
    if version == TESTED_PROXMOX or version.startswith(f"{TESTED_PROXMOX}."):
        return Finding(Verdict.PASS, version)
    return Finding(Verdict.WARN, f"{version}; the lab was only tested on {TESTED_PROXMOX}")


def check_topology(nodes: Collection[HostNode]) -> Finding:
    """Judge how many nodes there are.

    Args:
        nodes: The nodes.

    Returns:
        The verdict.
    """
    if len(nodes) == 1:
        return Finding(Verdict.PASS, "standalone, one node")
    names = ", ".join(node.name for node in nodes) or "none"
    return Finding(Verdict.FAIL, f"nodes: {names}; this version only works on one")


def check_node(node: HostNode) -> Finding:
    """Judge whether a node can be used at all.

    Args:
        node: The node.

    Returns:
        The verdict.
    """
    if node.is_online:
        return Finding(Verdict.PASS, f"{node.name} is online")
    return Finding(Verdict.FAIL, f"{node.name} is off")


def check_pool(pools: Collection[str]) -> Finding:
    """Judge the pool that holds everything the engine may touch.

    Args:
        pools: The pools.

    Returns:
        The verdict.
    """
    if LAB_POOL in pools:
        return Finding(Verdict.PASS, LAB_POOL)
    return Finding(Verdict.FAIL, f"the token sees no pool called {LAB_POOL}")


def check_lab_storage(node: HostNode) -> Finding:
    """Judge the storage of the templates and of the runs' disks.

    Args:
        node: The node.

    Returns:
        The verdict.
    """
    found = next((item for item in node.storages if item.name == LAB_STORAGE), None)
    if found is None or not found.space.accepts_disks:
        others = ", ".join(sorted(item.name for item in node.storages)) or "none"
        detail = f"no active {LAB_STORAGE} for VM disks, the only one supported; seen: {others}"
        return Finding(Verdict.FAIL, detail)
    space = found.space
    detail = (
        f"{LAB_STORAGE} ({found.kind}) has {space.free_gb:.1f} of {space.total_gb:.1f} GiB free"
    )
    return Finding(Verdict.PASS, detail)


def check_cpu(node: HostNode) -> Finding:
    """Tell what CPU a node has.

    Args:
        node: The node.

    Returns:
        The verdict.
    """
    if node.cores is None:
        return Finding(Verdict.UNKNOWN, "the token may not read it")
    return Finding(Verdict.PASS, f"{node.cores} logical CPUs")


def check_node_memory(node: HostNode) -> Finding:
    """Tell what memory a node has.

    Args:
        node: The node.

    Returns:
        The verdict.
    """
    if node.memory is None:
        return Finding(Verdict.UNKNOWN, "the token may not read it")
    total, available = (mb / MIB_PER_GIB for mb in (node.memory.total_mb, node.memory.available_mb))
    return Finding(Verdict.PASS, f"{available:.1f} of {total:.1f} GiB available")


def find_releases(node: HostNode, templates: Mapping[int, TemplateFacts]) -> dict[str, int]:
    """Find the newest release of each image on a node.

    Args:
        node: The node.
        templates: The templates that exist, by VM ID.

    Returns:
        The VM ID of each image that has one; an image's base is not a release.
    """
    newest: dict[str, tuple[str, int]] = {}
    for vm_id, template in templates.items():
        match = RELEASE.fullmatch(template.name)
        if match is None or template.node != node.name or match["image"] not in IMAGES:
            continue
        found = (match["revision"], vm_id)
        newest[match["image"]] = max(found, newest.get(match["image"], found))
    return {image: newest[image][1] for image in IMAGES if image in newest}


def check_releases(releases: Mapping[str, int]) -> Finding:
    """Judge whether every image has a release.

    Args:
        releases: The VM ID of each image's newest release.

    Returns:
        The verdict.
    """
    missing = [image for image in IMAGES if image not in releases]
    if missing:
        return Finding(Verdict.FAIL, f"no release of {', '.join(missing)}")
    found = ", ".join(f"{image} ({vm_id})" for image, vm_id in releases.items())
    return Finding(Verdict.PASS, found)


def check_lab_bridge(bridges: Collection[HostBridge]) -> Finding:
    """Judge the lab's bridge: a trunk that leads only to the gateway.

    Args:
        bridges: The node's bridges.

    Returns:
        The verdict.
    """
    bridge = next((item for item in bridges if item.name == LAB_BRIDGE), None)
    if bridge is None:
        return Finding(Verdict.FAIL, f"the token sees no bridge called {LAB_BRIDGE}")
    problems = []
    if not bridge.is_vlan_aware:
        problems.append("is not VLAN aware")
    if bridge.addresses:
        problems.append(f"gives the host an address in the lab ({', '.join(bridge.addresses)})")
    if bridge.ports:
        problems.append(f"is plugged into {', '.join(bridge.ports)}")
    if problems:
        return Finding(Verdict.FAIL, f"{LAB_BRIDGE} {', '.join(problems)}")
    return Finding(Verdict.PASS, f"{LAB_BRIDGE}: VLAN aware, no address and no physical port")


def check_address_plan(routes: Collection[Route], protected: Mapping[str, IPv4Address]) -> Finding:
    """Look for networks that the lab or the VPN would take over.

    Args:
        routes: The controller's routes.
        protected: Machines no run may reach, by name.

    Returns:
        The verdict; before the installation there is no route to the lab, and that is fine.
    """
    lab = IPv4Network(RUN_POOL)
    conflicts = [*find_route_conflicts(routes)]
    conflicts += [
        f"{name} ({address}) is inside the lab"
        for name, address in protected.items()
        if address in lab
    ]
    if conflicts:
        return Finding(Verdict.FAIL, "; ".join(conflicts))
    return Finding(Verdict.PASS, f"nothing here overlaps {lab} or the VPN")


def check_clock(offset_seconds: float) -> Finding:
    """Judge the host's clock against the controller's.

    Args:
        offset_seconds: How far ahead it is.

    Returns:
        The verdict.
    """
    detail = f"{abs(offset_seconds):.0f} s from the host's"
    drifts = abs(offset_seconds) > MAX_CLOCK_OFFSET_SECONDS
    return Finding(Verdict.WARN if drifts else Verdict.PASS, detail)
