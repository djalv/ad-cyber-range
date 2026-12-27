"""Addresses of a run's VMs: the segment gives the network, the seed gives the host (ADR-0020)."""

from __future__ import annotations

from ipaddress import IPv4Address, IPv4Interface
from types import MappingProxyType
from typing import TYPE_CHECKING

from adlab.engine.naming import stable_index
from adlab.models import Segment

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

# ADR-0020: the VLAN is also the third octet of the segment's 10.29.<vlan>.0/24.
SEGMENT_VLANS: Mapping[Segment, int] = MappingProxyType(
    {
        Segment.client: 10,
        Segment.server: 20,
        Segment.identity: 30,
        Segment.dmz: 40,
        Segment.telemetry: 50,
    }
)
# .1 is the gateway and .250 the containment probe (docs/network-plan.md).
FIRST_HOST = 10
LAST_HOST = 199
PROBE_HOST = 250


def get_gateway(vlan: int) -> IPv4Address:
    """Give the gateway's address on a segment.

    Args:
        vlan: The segment's VLAN.

    Returns:
        The address.
    """
    return IPv4Address(f"10.29.{vlan}.1")


def get_probe_address(vlan: int) -> IPv4Interface:
    """Give the containment probe's address on a segment.

    Args:
        vlan: The segment's VLAN.

    Returns:
        The address, with the segment's prefix length.
    """
    return IPv4Interface(f"10.29.{vlan}.{PROBE_HOST}/24")


def pick_address(
    seed: int, host_name: str, segment: Segment, taken: Collection[IPv4Interface]
) -> IPv4Interface:
    """Pick a VM's address: the same seed and name always give the same one.

    Args:
        seed: The scenario manifest's seed.
        host_name: The VM's host name.
        segment: The VM's segment.
        taken: Addresses the run already uses; the next free one is picked instead.

    Returns:
        The address, with the segment's prefix length.
    """
    hosts = LAST_HOST - FIRST_HOST + 1
    start = stable_index(seed, f"address:{host_name}", hosts)
    candidates = (
        IPv4Interface(f"10.29.{SEGMENT_VLANS[segment]}.{FIRST_HOST + (start + step) % hosts}/24")
        for step in range(hosts)
    )
    # A family has at most 16 VMs, so one of the 190 hosts is always free.
    return next(address for address in candidates if address not in taken)
