"""How a gateway differs from its policy: what is saved, and what pf made of it (ADR-0036)."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from ipaddress import IPv4Interface, IPv4Network, collapse_addresses
from itertools import groupby
from typing import TYPE_CHECKING

from adlab.engine.gateway_policy import (
    ADMIN_PEER,
    LAB_GROUP,
    TUNNEL,
    TUNNEL_GROUP,
    WAN,
    WAYS,
    render_rule,
)
from adlab.engine.installer import (
    FIXED,
    MARK,
    MARKED,
    Action,
    Change,
    Comparison,
    Item,
    Kind,
    mark_item,
)
from adlab.errors import InstallationError

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping

OLD_PREFIX = "adlab: "  # how the scripts before plan day 52 marked their rules
GUIDE = "networking/opnsense/README.md"
REPORTED = frozenset(
    {Kind.VLAN, Kind.PEER, Kind.INSTANCE, Kind.ALIAS, Kind.GROUP, Kind.RULE, Kind.INTERFACE}
)
DNS_AND_DHCP = (":53", ":67")
# OPNsense's own, on every interface. The lab's have IPv6 off, which is checked apart.
NEIGHBOUR_DISCOVERY = " inet6 proto ipv6-icmp "


@dataclass(frozen=True)
class LoadedRule:
    """A rule as pf shows it.

    Attributes:
        label: The saved rule it comes from.
    """

    text: str
    label: str = ""


@dataclass(frozen=True)
class Device:
    """A network device of the gateway."""

    addresses: frozenset[str]
    groups: frozenset[str]
    has_ipv6: bool


@dataclass(frozen=True)
class GatewayState:
    """What a gateway has saved, and what it is doing.

    Attributes:
        items: The saved objects, whoever they belong to.
        rules: What pf has loaded, in order.
        nat: The translations pf has loaded.
        tables: What the aliases stand for now.
        listeners: Each program that waits for packets, with the address it does it on.
    """

    version: str
    items: tuple[Item, ...]
    is_filtering: bool
    rules: tuple[LoadedRule, ...]
    nat: tuple[str, ...]
    tables: Mapping[str, frozenset[str]]
    devices: Mapping[str, Device]
    listeners: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Wan:
    """The gateway's place on the network that surrounds the lab."""

    device: str
    address: IPv4Interface


def find_wan(state: GatewayState) -> Wan:
    """Find the gateway's WAN.

    Args:
        state: The gateway.

    Returns:
        Its device and address.

    Raises:
        InstallationError: If it has no fixed address, which the policy is written with.
    """
    for item in state.items:
        if (item.kind, item.name) == (Kind.INTERFACE, WAN):
            try:
                address = IPv4Interface(f"{item.values['ipaddr']}/{item.values['subnet']}")
            except ValueError:
                break
            return Wan(item.values["if"], address)
    msg = f"the gateway's WAN has no fixed address: see {GUIDE}"
    raise InstallationError(msg)


def compare_policy(policy: Iterable[Item], state: GatewayState, installation_id: str) -> Comparison:
    """Compare what a gateway has saved with its policy.

    Args:
        policy: What it must have, in order.
        state: The gateway.
        installation_id: The installation, which marks what is its own.

    Returns:
        The differences. An object that is not the installation's is only ever reported: as a
        blocker if the policy needs its name, as a note if not.
    """
    changes, blockers, kept = [], [], set()
    for item in policy:
        old = _find(item, state, installation_id)
        kept.add((item.kind, old.ref) if old else None)
        blocker = _find_blocker(item, old, installation_id)
        if blocker:
            blockers.append(blocker)
        elif change := _make_change(item, old, installation_id):
            changes.append(change)
    others = [old for old in state.items if (old.kind, old.ref) not in kept]
    order = list(Kind)
    leftovers = [old for old in others if _get_owner(old) == installation_id]
    leftovers.sort(key=lambda old: order.index(old.kind), reverse=True)  # users before the used
    changes += [Change(Action.REMOVE, old, old) for old in leftovers]
    notes = tuple(
        f"{old.kind} {old.name} is not in the policy nor marked as the installation's; "
        "remove it by hand if nobody needs it"
        for old in others
        if _is_worth_telling(old) and old not in leftovers
    )
    return Comparison(tuple(changes), tuple(blockers), notes)


def list_drift(policy: Iterable[Item], state: GatewayState) -> tuple[str, ...]:
    """List what the gateway is not doing as its policy says, whatever it has saved.

    Args:
        policy: The policy.
        state: The gateway.

    Returns:
        Each difference; none once the policy is loaded.
    """
    items = tuple(policy)
    found = [] if state.is_filtering else ["pf is off"]
    found += _list_rule_drift(items, state)
    for alias in (item for item in items if item.kind is Kind.ALIAS):
        if alias.values["type"] in {"network", "host"}:
            loaded = "\n".join(state.tables.get(alias.name, ()))
            if not _is_same(loaded, alias.values["content"]):
                found.append(f"the table {alias.name} is not the alias")
    found += _list_device_drift(items, state)
    found += [
        f"{program} answers on {address}"
        for program, address in state.listeners
        if address.endswith(DNS_AND_DHCP)
    ]
    return tuple(found)


def list_openings(policy: Iterable[Item], state: GatewayState) -> tuple[str, ...]:
    """List the ways into or out of the lab that the policy does not know.

    Args:
        policy: The policy.
        state: The gateway.

    Returns:
        Each rule and translation that could be one; none on a gateway that is only the lab's.
    """
    ours = _list_own_rules(policy, state)
    wan = find_wan(state)
    own_addresses = rf"\((self|{re.escape(wan.device)})\)|{re.escape(str(wan.address.ip))}"
    to_itself = re.compile(rf"pass in .*\bon {re.escape(wan.device)} .* to ({own_addresses})( .*)?")
    openings = [
        f"a rule that is not the policy's: {rule.text}"
        for rule in state.rules
        if rule.label not in ours
        and not rule.text.startswith(("block ", "scrub ", "pass out "))
        and NEIGHBOUR_DISCOVERY not in rule.text
        and not to_itself.fullmatch(rule.text)
    ]
    translations = [line for line in state.nat if not line.startswith(("no nat ", "no rdr "))]
    return (*openings, *(f"a translation: {line}" for line in translations))


def list_open_ways(state: GatewayState) -> tuple[str, ...]:
    """Name the tables that let somebody into the lab now.

    Args:
        state: The gateway.

    Returns:
        The tables that are not empty.
    """
    return tuple(name for name in WAYS if state.tables.get(name))


def _find(item: Item, state: GatewayState, installation_id: str) -> Item | None:
    """Find the object that goes by an item's name, the installation's own if there are two."""
    same = [old for old in state.items if (old.kind, old.name) == (item.kind, item.name)]
    return min(same, key=lambda old: _get_owner(old) != installation_id, default=None)


def _get_owner(item: Item) -> str:
    mark = MARK.search(item.comment)
    return mark["owner"] if mark else ""


def _find_blocker(item: Item, old: Item | None, installation_id: str) -> str:
    name = f"{item.kind} {item.name}"
    if old is None:
        return _find_absence(item)
    owner = _get_owner(old)
    if owner not in {"", installation_id}:
        return f"{name} belongs to the installation {owner}"
    different = _list_differences(item, old)
    settings = ", ".join(f"{key}: {old.values.get(key) or 'none'}" for key in different)
    if different and item.kind in FIXED:
        return f"{name} exists with other settings ({settings})"
    if different and item.kind in MARKED and not owner:
        return f"{name} has no mark of this installation and other settings ({settings})"
    return ""


def _find_absence(item: Item) -> str:
    """Say why something that does not exist cannot simply be made."""
    if item.kind in FIXED:
        return f"{item.kind} {item.name} does not exist: see {GUIDE}"
    if item.name == ADMIN_PEER and "pubkey" not in item.values:
        return f"{item.kind} {item.name} does not exist yet: give its key with --controller-key"
    return ""


def _make_change(item: Item, old: Item | None, installation_id: str) -> Change | None:
    marked = mark_item(item, old, installation_id)
    if old is None:
        return Change(Action.CREATE, marked, None)
    marked = replace(marked, ref=old.ref)
    different = _list_differences(item, old)
    if different:
        values = {key: item.values.get(key, "") for key in (*item.values, *different)}
        return Change(Action.CHANGE, replace(marked, values=values), old)
    return Change(Action.ADOPT, marked, old) if marked.comment != old.comment else None


def _list_differences(item: Item, old: Item) -> list[str]:
    # A field of a rule that the policy does not name must not be there: it narrows or widens it.
    extra = [key for key in old.values if key not in item.values] if item.kind is Kind.RULE else []
    return [
        key
        for key in (*item.values, *extra)
        if not _is_same(item.values.get(key, ""), old.values.get(key, ""))
    ]


def _is_same(value: str, other: str) -> bool:
    return value == other or _normalize(value) == _normalize(other)


def _normalize(value: str) -> tuple[str, ...]:
    """Write a value one way only: OPNsense has several for "no", and networks may overlap."""
    if value in {"", "0"}:
        return ()
    entries = value.split("\n")
    try:
        networks = [IPv4Network(entry) for entry in entries]
    except ValueError:
        return tuple(sorted(entries))
    return tuple(map(str, collapse_addresses(networks)))


def _is_worth_telling(item: Item) -> bool:
    if item.kind is Kind.INTERFACE:  # the groups and the loopback are listed as interfaces too
        return bool(item.values["ipaddr"]) and item.values["if"] != "lo0"
    return item.kind in REPORTED


def _list_own_rules(policy: Iterable[Item], state: GatewayState) -> set[str]:
    names = {item.name for item in policy if item.kind is Kind.RULE}
    return {old.ref for old in state.items if old.kind is Kind.RULE and old.name in names}


def _list_rule_drift(policy: tuple[Item, ...], state: GatewayState) -> Iterator[str]:
    ours, device = _list_own_rules(policy, state), find_wan(state).device
    loaded = [rule.text for rule in state.rules if rule.label in ours]
    rules = [item.values for item in policy if item.kind is Kind.RULE]
    for interface, group in groupby(rules, key=lambda values: values["interface"]):
        wanted = [
            line
            for values in group
            if values["enabled"] == "1"
            for line in render_rule(values, device)
        ]
        place = f" on {device if interface == WAN else interface} "
        if [line for line in loaded if place in line] != wanted:
            yield f"the rules on {interface} are not the policy's, in its order"


def _list_device_drift(policy: Iterable[Item], state: GatewayState) -> Iterator[str]:
    nothing = Device(frozenset(), frozenset(), has_ipv6=False)
    lab = {
        item.values["if"]: item.values["ipaddr"]
        for item in policy
        if item.kind is Kind.INTERFACE and item.name != WAN
    }
    for name, address in lab.items():
        device = state.devices.get(name, nothing)
        if address not in device.addresses:
            yield f"{name} has not the address {address}"
        if LAB_GROUP not in device.groups:
            yield f"{name} is not in the group {LAB_GROUP}"
        if device.has_ipv6:
            yield f"{name} has IPv6"
    for name, device in state.devices.items():
        if LAB_GROUP in device.groups and name not in lab:
            yield f"{name} is in the group {LAB_GROUP}"
        if TUNNEL_GROUP in device.groups and device.has_ipv6:
            yield f"{name} has IPv6"
    if not any(
        TUNNEL_GROUP in device.groups and str(TUNNEL.ip) in device.addresses
        for device in state.devices.values()
    ):
        yield f"no tunnel has the address {TUNNEL.ip}"
