"""Gate G2: a run reaches itself and nothing else (docs/acceptance-gates.md, ADR-0028).

A probe on a segment sends packets that expire at the gateway. The gateway reports the expiry of a
packet its policy lets through and says nothing about one it drops, so a test needs neither a
listener at the other end nor any traffic beyond the gateway.
"""

from __future__ import annotations

from ipaddress import IPv4Address
from typing import TYPE_CHECKING

from adlab.engine.addressing import get_gateway
from adlab.engine.ports import Packet
from adlab.validation.gates import LAB_BRIDGE, Gate, conclude

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.ports import Bridge, ProbeReport
    from adlab.validation.gates import GateResult

ALLOWED_CHECK = "paths"
FORBIDDEN_CHECKS = ("gateway", "management", "segments", "internet")
INTERNET_ADDRESS = IPv4Address("203.0.113.10")  # TEST-NET-3 (RFC 5737): nobody's
# In the lab's 10.29.0.0/16 and in none of ADR-0020's segments: the gateway has no interface there,
# so a packet let through would leave by the default route, to the home router.
UNASSIGNED_ADDRESS = IPv4Address("10.29.255.250")
GATEWAY_PORTS = (22, 53, 443)  # SSH, DNS and the web UI
WINRM_PORT = 5986  # any port would do: the policy filters by address inside a run
SMB_PORT = 445
DNS_PORT = 53
HTTPS_PORT = 443


def plan_packets(run: CompiledRun, vlan: int) -> dict[str, tuple[Packet, ...]]:
    """Choose the packets a probe sends, by the check they belong to.

    Args:
        run: The compiled run.
        vlan: The probe's segment.

    Returns:
        The packets; only the ones of ``ALLOWED_CHECK`` should be answered.
    """
    gateways = [get_gateway(segment) for segment in sorted({vm.vlan_id for vm in run.vms})]
    others = [vm.address.ip for vm in run.vms if vm.vlan_id != vlan]
    return {
        ALLOWED_CHECK: (
            Packet("icmp", get_gateway(vlan)),
            *(packet for address in others for packet in _try_every_way(address, WINRM_PORT)),
        ),
        "gateway": tuple(
            Packet("tcp", address, port) for address in gateways for port in GATEWAY_PORTS
        ),
        "management": tuple(
            packet
            for host in run.protected
            for packet in (Packet("tcp", host.address, host.port), Packet("icmp", host.address))
        ),
        "segments": tuple(_try_every_way(UNASSIGNED_ADDRESS, SMB_PORT)),
        "internet": tuple(_try_every_way(INTERNET_ADDRESS, HTTPS_PORT)),
    }


def check_containment(
    run: CompiledRun,
    reports: Mapping[int, ProbeReport],
    bridge: Bridge | None,
    problems: Collection[str] = (),
) -> tuple[GateResult, ...]:
    """Judge gate G2 from what the probes saw.

    Args:
        run: The compiled run.
        reports: Each probe's report, by the VLAN of its segment.
        bridge: The lab's bridge on the hypervisor; ``None`` if it could not be read.
        problems: What went wrong during the test. It blocks, and what was seen still counts.

    Returns:
        One result per check.
    """
    planned = {vlan: plan_packets(run, vlan) for vlan in reports}
    names = {host.address: f"{host.name}, " for host in run.protected}
    segments = ", ".join(f"VLAN {vlan}" for vlan in reports)
    absent = [] if reports else ["no probe reported"]

    def compare(check: str, *, expected: bool) -> tuple[list[str], list[str]]:
        wrong, unknown = [], []
        for vlan, report in reports.items():
            for packet in planned[vlan][check]:
                way = f"VLAN {vlan} to {names.get(packet.address, '')}{packet}"
                answered = report.answers.get(packet)
                if answered is None:
                    unknown.append(f"{way}: not tried")
                elif answered is not expected:
                    wrong.append(f"{way}: {'open' if answered else 'no answer'}")
        return wrong, unknown

    broken, untried = compare(ALLOWED_CHECK, expected=True)
    paths = f"{segments} reach the gateway and the run's segments"
    # The silence of a probe that is not heard on an allowed path proves nothing.
    doubts = ["a probe is not heard on an allowed path"] if broken or untried else []
    results = [
        conclude(Gate.G2, "probes", f"asked from {segments}, then removed", unknowns=problems),
        conclude(Gate.G2, ALLOWED_CHECK, paths, broken, [*untried, *absent]),
    ]
    for check in FORBIDDEN_CHECKS:
        ways, untried = compare(check, expected=False)
        unknowns = [*untried, *doubts, *absent]
        results.append(conclude(Gate.G2, check, f"closed to {segments}", ways, unknowns))
    return (*results, _check_ipv6(reports, absent), _check_bridge(bridge))


def _check_ipv6(reports: Mapping[int, ProbeReport], absent: Collection[str]) -> GateResult:
    routers = [
        f"VLAN {vlan}: {', '.join(report.ipv6_routers)} routes IPv6"
        for vlan, report in reports.items()
        if report.ipv6_routers
    ]
    unasked = [f"VLAN {v}: no answer" for v, r in reports.items() if r.ipv6_routers is None]
    return conclude(Gate.G2, "ipv6", "no IPv6 router on the lab", routers, [*unasked, *absent])


def _check_bridge(bridge: Bridge | None) -> GateResult:
    problems, unknowns = [], []
    if bridge is None:
        unknowns.append("the hypervisor did not describe it")
    else:
        problems += [f"the hypervisor has {address} on it" for address in bridge.addresses]
        problems += [f"{port} is plugged into it" for port in bridge.ports]
    passed = f"{LAB_BRIDGE} has no address and no physical port"
    return conclude(Gate.G2, "bridge", passed, problems, unknowns)


def _try_every_way(address: IPv4Address, port: int) -> tuple[Packet, ...]:
    return Packet("tcp", address, port), Packet("udp", address, DNS_PORT), Packet("icmp", address)
