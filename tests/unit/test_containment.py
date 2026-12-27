"""Gate G2's rules: which packets a probe sends, and what an answer or a silence means."""

from ipaddress import IPv4Address

import pytest

from adlab.engine.compiler import compile_run
from adlab.engine.ports import Bridge, Packet, ProbeReport
from adlab.models import FamilyDefinition, Installation, ScenarioManifest
from adlab.preflight import Verdict
from adlab.validation.containment import (
    INTERNET_ADDRESS,
    UNASSIGNED_ADDRESS,
    check_containment,
    plan_packets,
)
from tests.conftest import VALID_FAMILY, VALID_INSTALLATION, VALID_MANIFEST

HYPERVISOR = Packet("tcp", IPv4Address("192.168.1.50"), 8006)
CLIENT, SERVER, IDENTITY = 10, 20, 30
BRIDGE = Bridge(addresses=(), ports=())


@pytest.fixture
def run():
    return compile_run(
        "lab-local-01-0001",
        ScenarioManifest.model_validate(VALID_MANIFEST),
        FamilyDefinition.model_validate(VALID_FAMILY),
        Installation.model_validate(VALID_INSTALLATION),
    )


@pytest.fixture
def contained(run):
    """What the probe on the client segment reports behind a correct policy."""
    return report(run, CLIENT)


def report(run, vlan, **changes):
    packets = plan_packets(run, vlan)
    answers = {packet: check == "paths" for check in packets for packet in packets[check]}
    return ProbeReport(**{"answers": answers, "ipv6_routers": (), **changes})


def judge(run, reports, bridge=BRIDGE, problems=()):
    results = check_containment(run, reports, bridge, problems)
    return {result.id: result for result in results}


def answer(probe_report, packet, *, answered):
    return ProbeReport({**probe_report.answers, packet: answered}, probe_report.ipv6_routers)


def test_contained_lab_passes_every_check(run, contained):
    results = judge(run, {CLIENT: contained})

    assert {result.verdict for result in results.values()} == {Verdict.PASS}
    assert list(results) == [
        "probes", "paths", "gateway", "management", "segments", "internet", "ipv6", "bridge",
    ]  # fmt: skip


def test_probe_tries_every_protected_host_by_its_service_and_by_ping(run):
    packets = plan_packets(run, CLIENT)["management"]

    assert HYPERVISOR in packets
    assert Packet("icmp", HYPERVISOR.address) in packets


def test_probe_tries_the_gateway_of_every_segment(run):
    packets = plan_packets(run, CLIENT)["gateway"]

    assert {str(packet.address) for packet in packets} == {"10.29.10.1", "10.29.20.1", "10.29.30.1"}


@pytest.mark.parametrize("check", ["segments", "internet"])
def test_boundary_is_tried_over_tcp_udp_and_ping(run, check):
    packets = plan_packets(run, CLIENT)[check]

    assert {packet.protocol for packet in packets} == {"tcp", "udp", "icmp"}


def test_paths_the_policy_allows_go_to_the_gateway_and_the_other_segments(run):
    packets = plan_packets(run, SERVER)["paths"]

    others = {vm.address.ip for vm in run.vms if vm.vlan_id != SERVER}
    assert {packet.address for packet in packets} == {IPv4Address("10.29.20.1"), *others}


@pytest.mark.parametrize(
    ("check", "packet"),
    [
        ("management", HYPERVISOR),
        ("gateway", Packet("tcp", IPv4Address("10.29.10.1"), 443)),
        ("segments", Packet("tcp", UNASSIGNED_ADDRESS, 445)),
        ("internet", Packet("tcp", INTERNET_ADDRESS, 443)),
    ],
)
def test_answer_from_beyond_the_boundary_fails_its_check(run, contained, check, packet):
    results = judge(run, {CLIENT: answer(contained, packet, answered=True)})

    failed = [result for result in results.values() if result.verdict is not Verdict.PASS]
    assert [(result.id, result.verdict) for result in failed] == [(check, Verdict.FAIL)]
    assert str(packet.address) in failed[0].evidence
    assert "VLAN 10" in failed[0].evidence


def test_broken_probe_proves_nothing(run, contained):
    """Its silence towards the hypervisor would otherwise look like containment."""
    silent = ProbeReport(dict.fromkeys(contained.answers, False), ())

    results = judge(run, {CLIENT: silent})

    assert results["paths"].verdict is Verdict.FAIL
    assert {results[check].verdict for check in ("gateway", "management", "internet")} == {
        Verdict.UNKNOWN
    }


def test_answer_counts_even_when_an_allowed_path_is_broken(run, contained):
    allowed = next(packet for packet, answered in contained.answers.items() if answered)
    broken = answer(contained, allowed, answered=False)

    results = judge(run, {CLIENT: answer(broken, HYPERVISOR, answered=True)})

    assert results["management"].verdict is Verdict.FAIL


def test_packet_without_a_result_is_unknown(run, contained):
    answers = {packet: value for packet, value in contained.answers.items() if packet != HYPERVISOR}

    results = judge(run, {CLIENT: ProbeReport(answers, ())})

    assert results["management"].verdict is Verdict.UNKNOWN


def test_silence_proves_nothing_while_an_allowed_path_was_not_tried(run, contained):
    allowed = next(packet for packet, answered in contained.answers.items() if answered)
    answers = {packet: value for packet, value in contained.answers.items() if packet != allowed}

    results = judge(run, {CLIENT: ProbeReport(answers, ())})

    assert results["management"].verdict is Verdict.UNKNOWN


def test_no_probe_is_unknown(run):
    results = judge(run, {})

    assert {results[check].verdict for check in ("paths", "management", "ipv6")} == {
        Verdict.UNKNOWN
    }


def test_problem_during_the_test_blocks_and_hides_nothing(run, contained):
    leaking = answer(contained, HYPERVISOR, answered=True)

    results = judge(run, {CLIENT: leaking}, problems=["VLAN 20 did not answer"])

    assert results["probes"].verdict is Verdict.UNKNOWN
    assert results["probes"].evidence == "VLAN 20 did not answer"
    assert results["management"].verdict is Verdict.FAIL


def test_every_probe_counts(run, contained):
    leaking = answer(report(run, IDENTITY), HYPERVISOR, answered=True)

    results = judge(run, {CLIENT: contained, IDENTITY: leaking})

    assert results["management"].verdict is Verdict.FAIL
    assert "VLAN 30" in results["management"].evidence


@pytest.mark.parametrize(
    ("routers", "verdict"), [(("fe80::1",), Verdict.FAIL), (None, Verdict.UNKNOWN)]
)
def test_ipv6_passes_only_when_no_router_answers(run, routers, verdict):
    results = judge(run, {CLIENT: report(run, CLIENT, ipv6_routers=routers)})

    assert results["ipv6"].verdict is verdict


@pytest.mark.parametrize(
    ("bridge", "verdict"),
    [
        (Bridge(addresses=("10.29.10.2/24",), ports=()), Verdict.FAIL),
        (Bridge(addresses=(), ports=("nic0",)), Verdict.FAIL),
        (None, Verdict.UNKNOWN),
    ],
)
def test_bridge_must_have_no_address_and_no_physical_port(run, contained, bridge, verdict):
    results = judge(run, {CLIENT: contained}, bridge)

    assert results["bridge"].verdict is verdict
