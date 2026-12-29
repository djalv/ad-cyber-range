"""The gateway's default-deny policy: what ``adlab gateway`` makes OPNsense converge to (ADR-0036).

networking/opnsense/policy.reference.md explains every rule. The values are OPNsense's own fields.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from ipaddress import IPv4Address, IPv4Interface, IPv4Network, collapse_addresses
from typing import TYPE_CHECKING

from adlab.engine.addressing import SEGMENT_VLANS, get_gateway
from adlab.engine.installer import Item, Kind
from adlab.models import Segment

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping

# pf tables that only the engine fills, through the API. They are never saved, so a gateway that
# restarts comes back closed (ADR-0029).
ADMIN_TABLE = "ADMIN_OPEN"
STUDENT_TABLE = "RUN_ALLOWED"
TUNNEL = IPv4Interface("10.220.0.1/24")
ADMIN_ADDRESS = "10.220.0.2"
STUDENT_ADDRESS = "10.220.0.10"
WAYS = {ADMIN_TABLE: ADMIN_ADDRESS, STUDENT_TABLE: STUDENT_ADDRESS}
ADMIN_PEER = "admin-controller"
STUDENT_PEER = "student"
WIREGUARD_PORT = 51820

WAN = "wan"
LAB_GROUP = "LAB"
TUNNEL_GROUP = "wireguard"  # OPNsense's own group of every WireGuard device
LAB_PARENT = "vtnet1"
# The names OPNsense gives the interfaces of the segments that exist on the gateway.
LAB_INTERFACES = {"lan": Segment.client, "opt1": Segment.server, "opt2": Segment.identity}
ADMIN_PORTS = ("22", "5985", "5986")  # SSH, and WinRM over HTTP and HTTPS

FIRST_SEQUENCE, SEQUENCE_STEP = 100, 10


@dataclass(frozen=True)
class Rule:
    """A rule of the policy. All are inbound and quick: on an interface the first match wins.

    Attributes:
        destination: An alias, ``any``, or ``(self)`` for every address of the gateway.
        is_inverted: Whether it is about anything but the destination.
        is_way: Whether it lets somebody into the lab, once its table is filled.
    """

    name: str
    interface: str
    action: str = "block"
    protocol: str = "any"
    source: str = "any"
    destination: str = "any"
    port: str = ""
    family: str = "inet"
    is_inverted: bool = False
    is_way: bool = False


# In this order.
RULES = (
    Rule("No IPv6 in the lab", LAB_GROUP, family="inet6"),
    Rule("Ping the gateway", LAB_GROUP, "pass", "ICMP", "LAB_NETS", "LAB_GATEWAYS"),
    Rule("NTP from the gateway", LAB_GROUP, "pass", "UDP", "LAB_NETS", "LAB_GATEWAYS", "123"),
    # Before the next rule: the gateway's own lab addresses are inside LAB_NETS.
    Rule("Nothing else on the gateway (web UI, SSH, DNS)", LAB_GROUP, destination="(self)"),
    Rule("Traffic inside the run", LAB_GROUP, "pass", "any", "LAB_NETS", "LAB_NETS"),
    Rule("Lab to management", LAB_GROUP, destination="MGMT_NETS"),
    Rule("Lab to other private networks", LAB_GROUP, destination="RFC1918"),
    Rule("Lab to the Internet", LAB_GROUP),
    Rule("No IPv6 in the tunnel", TUNNEL_GROUP, family="inet6"),
    Rule("Nothing on the gateway from the tunnel", TUNNEL_GROUP, destination="(self)"),
    Rule(
        "ADMIN_PATH: SSH and WinRM from the controller",
        TUNNEL_GROUP,
        "pass",
        "TCP",
        ADMIN_TABLE,
        "LAB_NETS",
        "ADMIN_PORTS",
        is_way=True,
    ),
    Rule(
        "ADMIN_PATH: ping from the controller",
        TUNNEL_GROUP,
        "pass",
        "ICMP",
        ADMIN_TABLE,
        "LAB_NETS",
        is_way=True,
    ),
    # Before the next rule: whatever the engine, or a thief of its key, puts in the table.
    Rule(
        "Student: never outside the lab",
        TUNNEL_GROUP,
        source="VPN_STUDENTS",
        destination="LAB_NETS",
        is_inverted=True,
    ),
    Rule(
        "Student: the run that is open",
        TUNNEL_GROUP,
        "pass",
        "any",
        "VPN_STUDENTS",
        STUDENT_TABLE,
        is_way=True,
    ),
    Rule("Tunnel peer to peer", TUNNEL_GROUP, destination="VPN_NET"),
    Rule("Tunnel to management", TUNNEL_GROUP, destination="MGMT_NETS"),
    Rule("Tunnel to anything else", TUNNEL_GROUP),
    Rule("WireGuard from the home LAN", WAN, "pass", "UDP", WAN, "wanip", str(WIREGUARD_PORT)),
)
WAY_RULES = frozenset(rule.name for rule in RULES if rule.is_way)


def list_policy(wan: IPv4Interface, protected: Collection[IPv4Address]) -> tuple[Item, ...]:
    """List what the gateway must have, in the order it has to be made.

    Args:
        wan: The gateway's address on the network that surrounds the lab.
        protected: The machines no run may ever reach.

    Returns:
        The items, without the installation's mark.
    """
    peers = {ADMIN_PEER: {"enabled": "1", "tunneladdress": f"{ADMIN_ADDRESS}/32"}}
    # Whose key it is, and whether it works, is the engine's business (ADR-0029).
    peers[STUDENT_PEER] = {"tunneladdress": f"{STUDENT_ADDRESS}/32"}
    instance = {
        "enabled": "1",
        "port": str(WIREGUARD_PORT),
        "tunneladdress": str(TUNNEL),
        "disableroutes": "0",
        "peers": ",".join(peers),
    }
    return (
        # Manual outbound NAT with no rule: a packet that a broken rule lets out keeps its source.
        _setting("outbound NAT", "advanced"),
        # The lab's DNS is its domain controllers', and its addresses are static.
        _setting("Unbound", "0"),
        _setting("dnsmasq", "0"),
        _setting("WireGuard", "1"),
        Item(Kind.INTERFACE, WAN, {"enable": "1", "ipaddrv6": ""}),
        *_list_interfaces(),
        *(Item(Kind.PEER, name, values) for name, values in peers.items()),
        Item(Kind.INSTANCE, "adlab", instance),
        *_list_aliases(wan, protected),
        Item(
            Kind.GROUP,
            LAB_GROUP,
            {"members": ",".join(LAB_INTERFACES), "nogroup": "0", "sequence": "0"},
            "The lab VLANs: every rule of the containment policy applies to them",
        ),
        *(
            _write_rule(rule, FIRST_SEQUENCE + SEQUENCE_STEP * number)
            for number, rule in enumerate(RULES)
        ),
    )


def hold_closed(policy: Iterable[Item]) -> tuple[Item, ...]:
    """Take out of a policy what lets somebody into the lab, whatever the tables hold.

    Args:
        policy: The policy.

    Returns:
        The same items, with those rules disabled.
    """
    return tuple(
        replace(item, values={**item.values, "enabled": "0"})
        if item.kind is Kind.RULE and item.name in WAY_RULES
        else item
        for item in policy
    )


def render_rule(values: Mapping[str, str], wan_device: str) -> tuple[str, ...]:
    """Write a rule as ``pfctl -P -sr`` shows it once it is loaded.

    Args:
        values: The rule's fields.
        wan_device: The device of the WAN interface.

    Returns:
        One line for each of its ports.
    """
    is_pass = values["action"] == "pass"
    names = {"any": "any", "(self)": "(self)", WAN: f"({wan_device}:network)"}
    names["wanip"] = f"({wan_device})"
    source, destination = (
        names.get(name, f"<{name}>") for name in (values["source_net"], values["destination_net"])
    )
    interface = wan_device if values["interface"] == WAN else values["interface"]
    protocol = values["protocol"].lower()
    words = ["pass in quick" if is_pass else "block drop in log quick"]
    words += ["on", interface, values["ipprotocol"]]
    words += [] if protocol == "any" else ["proto", protocol]
    inverted = "! " if values.get("destination_not") == "1" else ""
    is_any = source == destination == "any"
    words.append("all" if is_any else f"from {source} to {inverted}{destination}")
    end = [f"icmp-type {values['icmptype']}"] if values.get("icmptype") else []
    if is_pass:
        end += ["flags S/SA"] if protocol in {"any", "tcp"} else []
        end.append("keep state")
    port = values.get("destination_port", "")
    ports = ADMIN_PORTS if port == "ADMIN_PORTS" else (port,)
    return tuple(" ".join([*words, *([f"port = {one}"] if one else []), *end]) for one in ports)


def _setting(name: str, value: str) -> Item:
    return Item(Kind.SETTING, name, {"value": value})


def _list_interfaces() -> Iterable[Item]:
    for name, segment in LAB_INTERFACES.items():
        vlan = SEGMENT_VLANS[segment]
        device = f"{LAB_PARENT}_vlan{vlan}"
        yield Item(Kind.VLAN, device, {"if": LAB_PARENT, "tag": str(vlan)})
        values = {"enable": "1", "if": device, "descr": segment.value.replace("-", "_")}
        address = {"ipaddr": str(get_gateway(vlan)), "subnet": "24", "ipaddrv6": ""}
        yield Item(Kind.INTERFACE, name, values | address)


def _list_aliases(wan: IPv4Interface, protected: Collection[IPv4Address]) -> Iterable[Item]:
    gateways = [get_gateway(SEGMENT_VLANS[segment]) for segment in LAB_INTERFACES.values()]
    management = [wan.network, *(IPv4Network(a) for a in protected if a not in TUNNEL.network)]
    private = ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
    # Only the segments with an interface here: the rest of 10.29.0.0/16 has no route but the
    # default one, so a rule that passes it sends the lab's packets to the home router.
    networks = [IPv4Interface(f"{address}/24").network for address in gateways]
    for name, kind, entries, purpose in (
        ("LAB_NETS", "network", networks, "The lab segments this gateway serves (ADR-0020)"),
        ("LAB_GATEWAYS", "host", gateways, "The gateway address on each lab VLAN"),
        (
            "MGMT_NETS",
            "network",
            collapse_addresses(management),
            "Management: the network around the lab and every machine no run may reach",
        ),
        ("RFC1918", "network", private, "Private IPv4 (RFC 1918)"),
        ("VPN_NET", "network", [TUNNEL.network], "The WireGuard tunnel (ADR-0020)"),
        ("VPN_STUDENTS", "host", [STUDENT_ADDRESS], "The student peers"),
        (ADMIN_TABLE, "external", [], "ADMIN_PATH: the controller, while it configures a run"),
        (STUDENT_TABLE, "external", [], "The segments of the run that is open to its student"),
        ("ADMIN_PORTS", "port", ADMIN_PORTS, "SSH and WinRM (HTTP, HTTPS)"),
    ):
        content = "\n".join(map(str, entries))
        yield Item(Kind.ALIAS, name, {"enabled": "1", "type": kind, "content": content}, purpose)


def _write_rule(rule: Rule, sequence: int) -> Item:
    values = {
        "enabled": "1",
        "sequence": str(sequence),
        "action": rule.action,
        "quick": "1",
        "interface": rule.interface,
        "direction": "in",
        "statetype": "keep",
        "ipprotocol": rule.family,
        "protocol": rule.protocol,
        "source_net": rule.source,
        "destination_net": rule.destination,
        "destination_not": "1" if rule.is_inverted else "0",
        "destination_port": rule.port,
        "icmptype": "echoreq" if rule.protocol == "ICMP" else "",
        "log": "1" if rule.action == "block" else "0",
        # The peers share the WAN's network: reply-to would send the answers to the router.
        "disablereplyto": "1" if rule.interface == WAN else "0",
    }
    return Item(Kind.RULE, rule.name, values, rule.name)
