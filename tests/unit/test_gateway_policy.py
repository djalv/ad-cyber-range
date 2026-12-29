"""The gateway's default-deny policy: what it lets through, and how pf shows it once loaded."""

import json
import re
from ipaddress import IPv4Address, IPv4Interface, ip_network
from pathlib import Path

import pytest

from adlab.engine.gateway_policy import (
    ADMIN_ADDRESS,
    ADMIN_TABLE,
    STUDENT_ADDRESS,
    STUDENT_TABLE,
    hold_closed,
    list_policy,
    render_rule,
)
from adlab.engine.installer import Kind

FIXTURE = Path(__file__).parents[1] / "fixtures/opnsense/gateway-state.json"
WAN = IPv4Interface("192.168.1.241/24")
PROTECTED = [IPv4Address(a) for a in ("192.168.1.1", "192.168.1.50", STUDENT_ADDRESS)]
DC, CLIENT = "10.29.30.40", "10.29.10.20"


@pytest.fixture
def policy():
    return list_policy(WAN, PROTECTED)


def pick(policy, kind):
    return {item.name: item.values for item in policy if item.kind is kind}


class Firewall:
    """Decides as pf does with quick rules: on each interface, the first that matches."""

    def __init__(self, policy, **tables):
        self.rules = list(pick(policy, Kind.RULE).values())
        self.aliases = {
            name: values["content"].split() for name, values in pick(policy, Kind.ALIAS).items()
        }
        self.aliases |= {ADMIN_TABLE: [], STUDENT_TABLE: []} | tables

    def passes(self, interface, source, destination, port=("any", 0), family="inet"):
        for rule in self.rules:
            if (rule["interface"], rule["ipprotocol"], rule["enabled"]) == (interface, family, "1"):
                aims = self.covers(rule["destination_net"], destination)
                if (
                    self.covers(rule["source_net"], source)
                    and aims != (rule.get("destination_not") == "1")
                    and self.takes(rule, *port)
                ):
                    return rule["action"] == "pass"
        return False  # OPNsense's own last word

    def covers(self, name, address):
        if name == "any":
            return True
        if name == "(self)":
            gateways = self.aliases["LAB_GATEWAYS"]
            return address in {*gateways, "10.220.0.1", str(WAN.ip)}
        return any(IPv4Address(address) in ip_network(entry) for entry in self.aliases[name])

    def takes(self, rule, protocol, port):
        if rule["protocol"] == "any":
            return True
        ports = rule.get("destination_port", "")
        accepted = self.aliases.get(ports, [ports])
        return rule["protocol"].lower() == protocol and (not ports or str(port) in accepted)


@pytest.mark.parametrize("interface", ["LAB", "wireguard"])
@pytest.mark.parametrize("family", ["inet", "inet6"])
def test_every_lab_interface_denies_by_default(policy, interface, family):
    rules = [
        rule
        for rule in pick(policy, Kind.RULE).values()
        if rule["interface"] == interface and rule["ipprotocol"] == family
    ]

    assert rules[-1]["action"] == "block"
    assert (rules[-1]["protocol"], rules[-1]["source_net"], rules[-1]["destination_net"]) == (
        ("any",) * 3
    )
    assert family == "inet" or len(rules) == 1


@pytest.mark.parametrize(
    ("destination", "port"),
    [
        ("192.168.1.50", ("tcp", 8006)),
        ("192.168.1.241", ("tcp", 443)),
        ("10.29.30.1", ("tcp", 22)),
        ("10.29.30.1", ("udp", 53)),
        ("10.29.40.5", ("tcp", 445)),
        ("10.220.0.10", ("tcp", 22)),
        ("172.16.1.1", ("tcp", 80)),
        ("8.8.8.8", ("udp", 53)),
    ],
)
def test_lab_reaches_nothing_outside_itself(policy, destination, port):
    assert not Firewall(policy).passes("LAB", DC, destination, port)


def test_lab_reaches_itself_and_the_gateways_clock(policy):
    firewall = Firewall(policy)

    assert firewall.passes("LAB", CLIENT, DC, ("tcp", 445))
    assert firewall.passes("LAB", DC, "10.29.30.1", ("udp", 123))
    assert firewall.passes("LAB", DC, "10.29.30.1", ("icmp", 0))


def test_nobody_enters_while_the_tables_are_empty(policy):
    firewall = Firewall(policy)

    assert not firewall.passes("wireguard", ADMIN_ADDRESS, DC, ("tcp", 22))
    assert not firewall.passes("wireguard", STUDENT_ADDRESS, DC, ("tcp", 445))


def test_each_table_lets_in_only_its_own(policy):
    firewall = Firewall(policy, **{ADMIN_TABLE: [ADMIN_ADDRESS], STUDENT_TABLE: ["10.29.30.0/24"]})

    assert firewall.passes("wireguard", ADMIN_ADDRESS, DC, ("tcp", 5985))
    assert not firewall.passes("wireguard", ADMIN_ADDRESS, DC, ("tcp", 445))
    assert firewall.passes("wireguard", STUDENT_ADDRESS, DC, ("tcp", 445))
    assert not firewall.passes("wireguard", STUDENT_ADDRESS, CLIENT, ("tcp", 445))


@pytest.mark.parametrize("destination", ["192.168.1.50", "10.220.0.2", "8.8.8.8", "10.29.30.1"])
def test_student_never_leaves_the_lab_whatever_the_table_holds(policy, destination):
    firewall = Firewall(policy, **{STUDENT_TABLE: ["0.0.0.0/0"]})

    assert not firewall.passes("wireguard", STUDENT_ADDRESS, destination)


def test_held_closed_lets_nobody_in_whatever_the_tables_hold(policy):
    closed = Firewall(
        hold_closed(policy), **{ADMIN_TABLE: [ADMIN_ADDRESS], STUDENT_TABLE: ["10.29.0.0/16"]}
    )

    assert not closed.passes("wireguard", ADMIN_ADDRESS, DC, ("tcp", 22))
    assert not closed.passes("wireguard", ADMIN_ADDRESS, DC, ("icmp", 0))
    assert not closed.passes("wireguard", STUDENT_ADDRESS, DC, ("tcp", 445))
    assert closed.passes("LAB", CLIENT, DC, ("tcp", 445))


def test_management_is_the_home_network_and_every_protected_machine():
    policy = list_policy(WAN, [*PROTECTED, IPv4Address("172.20.0.9")])

    # Not the tunnel's address: its own rules look after it.
    assert pick(policy, Kind.ALIAS)["MGMT_NETS"]["content"].split() == [
        "172.20.0.9/32",
        "192.168.1.0/24",
    ]


def test_rules_read_as_pf_shows_them_on_the_gateway(policy):
    state = json.loads(FIXTURE.read_text(encoding="utf-8"))
    ours = {
        item["ref"]
        for item in state["items"]
        if item["kind"] == "rule" and item["comment"].startswith("adlab: ")
    }
    loaded = [re.fullmatch(r'(.*) label "(.*)"', line) for line in state["rules"]]
    text = [match[1] for match in loaded if match and match[2] in ours]

    rules = pick(policy, Kind.RULE).values()
    assert [line for rule in rules for line in render_rule(rule, "vtnet0")] == text
