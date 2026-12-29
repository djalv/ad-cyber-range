"""What differs between the gateway and its policy, and what is only reported."""

import json
from dataclasses import replace
from ipaddress import IPv4Address, IPv4Interface

import pytest

from adlab.engine.gateway_policy import list_policy
from adlab.engine.gateway_state import (
    LoadedRule,
    compare_policy,
    find_wan,
    list_drift,
    list_openings,
)
from adlab.engine.installer import Action, Kind
from adlab.errors import InstallationError
from adlab.networking.gateway_ssh import parse_state
from tests.gateway import read_fixture

ID = "lab-local-01"
MARK = f"[adlab:{ID}]"
WAN_ADDRESS = IPv4Interface("192.168.1.241/24")


@pytest.fixture
def state():
    return parse_state(json.dumps(read_fixture()))


@pytest.fixture
def policy(state):
    return list_policy(find_wan(state).address, [IPv4Address("192.168.1.50")])


def edit(state, kind, name, comment=None, **values):
    """Change one saved object, as somebody in the web interface would."""
    items = tuple(
        replace(
            item,
            values={**item.values, **values},
            comment=item.comment if comment is None else comment,
        )
        if (item.kind, item.name) == (kind, name)
        else item
        for item in state.items
    )
    return replace(state, items=items)


def describe(comparison):
    return {
        (change.action, change.wanted.kind, change.wanted.name) for change in comparison.changes
    }


def test_gateway_made_by_the_old_scripts_is_adopted_as_it_is(policy, state):
    comparison = compare_policy(policy, state, ID)

    assert comparison.blockers == ()
    assert {change.action for change in comparison.changes} == {Action.ADOPT}
    marked = [
        item for item in policy if item.kind in {Kind.VLAN, Kind.ALIAS, Kind.GROUP, Kind.RULE}
    ]
    assert len(comparison.changes) == len(marked)
    rule = next(c for c in comparison.changes if c.wanted.name == "Lab to the Internet")
    assert rule.wanted.comment == f"adlab: Lab to the Internet {MARK}"


def test_what_nobody_planned_is_reported_and_stays(policy, state):
    comparison = compare_policy(policy, state, ID)

    names = [note.split(" is not ")[0] for note in comparison.notes]
    assert names == ["alias ADMIN_CONTROLLER", "alias VPN_ADMIN", "alias RUN_SCOPE"]


def test_object_of_ours_that_changed_is_put_right(policy, state):
    changed = edit(state, Kind.ALIAS, "LAB_NETS", f"Lab {MARK}", content="10.29.0.0/16")

    change = next(
        c for c in compare_policy(policy, changed, ID).changes if c.wanted.name == "LAB_NETS"
    )

    assert change.action is Action.CHANGE
    assert change.wanted.values["content"].split()[0] == "10.29.10.0/24"
    assert change.wanted.comment == f"Lab {MARK}"


def test_rule_of_ours_loses_a_field_the_policy_does_not_have(policy, state):
    name = "Lab to the Internet"
    changed = edit(state, Kind.RULE, name, f"{name} {MARK}", source_not="1", sched="nights")

    change = next(c for c in compare_policy(policy, changed, ID).changes if c.wanted.name == name)

    assert change.action is Action.CHANGE
    assert (change.wanted.values["source_not"], change.wanted.values["sched"]) == ("", "")


def test_difference_in_an_object_that_is_not_ours_only_stops_the_plan(policy, state):
    changed = edit(state, Kind.ALIAS, "LAB_NETS", content="10.29.0.0/16")

    comparison = compare_policy(policy, changed, ID)

    assert (Action.CHANGE, Kind.ALIAS, "LAB_NETS") not in describe(comparison)
    assert comparison.blockers == (
        "alias LAB_NETS has no mark of this installation and other settings "
        "(content: 10.29.0.0/16)",
    )


def test_object_of_another_installation_stops_the_plan(policy, state):
    changed = edit(state, Kind.GROUP, "LAB", "Lab [adlab:elsewhere]")

    blockers = compare_policy(policy, changed, ID).blockers

    assert blockers == ("group LAB belongs to the installation elsewhere",)


@pytest.mark.parametrize(
    ("kind", "name", "key", "value"),
    [
        (Kind.INTERFACE, "lan", "ipaddr", "10.29.10.9"),
        (Kind.INTERFACE, "opt2", "ipaddrv6", "track6"),
        (Kind.INTERFACE, "wan", "ipaddrv6", "dhcp6"),
        (Kind.VLAN, "vtnet1_vlan20", "if", "vtnet0"),
    ],
)
def test_interfaces_are_checked_and_never_changed(state, kind, name, key, value):
    policy = list_policy(WAN_ADDRESS, [])

    comparison = compare_policy(policy, edit(state, kind, name, **{key: value}), ID)

    assert comparison.blockers == (f"{kind} {name} exists with other settings ({key}: {value})",)


def test_interface_that_does_not_exist_stops_the_plan(policy, state):
    without = replace(state, items=tuple(item for item in state.items if item.name != "opt1"))

    blockers = compare_policy(policy, without, ID).blockers

    assert blockers == ("interface opt1 does not exist: see networking/opnsense/README.md",)


def test_object_of_ours_that_nobody_needs_is_removed_after_what_used_it(policy, state):
    changed = edit(state, Kind.ALIAS, "RUN_SCOPE", f"Old {MARK}")
    old = next(item for item in state.items if item.name == "Lab to the Internet")
    extra = replace(old, name="Old rule", comment=f"Old rule {MARK}", ref="old-rule")
    changed = replace(changed, items=(*changed.items, extra))

    removed = [
        change.wanted.name
        for change in compare_policy(policy, changed, ID).changes
        if change.action is Action.REMOVE
    ]

    assert removed == ["Old rule", "RUN_SCOPE"]


def test_second_copy_of_a_rule_of_ours_is_removed(policy, state):
    name = "Lab to the Internet"
    marked = edit(state, Kind.RULE, name, f"{name} {MARK}")
    copy = replace(next(i for i in marked.items if i.name == name), ref="copy")
    marked = replace(marked, items=(*marked.items, copy))

    about = [c for c in compare_policy(policy, marked, ID).changes if c.wanted.name == name]

    assert [(change.action, change.wanted.ref) for change in about] == [(Action.REMOVE, "copy")]


def test_the_students_key_is_the_engines_business(policy, state):
    changed = edit(state, Kind.PEER, "student", pubkey="another", enabled="1")

    assert compare_policy(policy, changed, ID) == compare_policy(policy, state, ID)


def test_students_address_is_not(policy, state):
    changed = edit(state, Kind.PEER, "student", tunneladdress="10.220.0.10/32,10.29.0.0/16")

    assert (Action.CHANGE, Kind.PEER, "student") in describe(compare_policy(policy, changed, ID))


# ── what pf has loaded ─────────────────────────────────────────────────────────────────────


def test_real_gateway_has_the_policy_loaded_and_nothing_else_open(policy, state):
    assert list_drift(policy, state) == ()
    assert list_openings(policy, state) == ()


def swap(rules):
    first, second, *rest = rules
    return (*rest, second, first)


@pytest.mark.parametrize(
    ("change", "drift"),
    [
        ({"is_filtering": False}, "pf is off"),
        ({"rules": ()}, "the rules on LAB are not the policy's, in its order"),
        ({"tables": {}}, "the table LAB_NETS is not the alias"),
        ({"devices": {}}, "vtnet1_vlan10 has not the address 10.29.10.1"),
        ({"listeners": (("dnsmasq", "*:53"),)}, "dnsmasq answers on *:53"),
        ({"listeners": (("dhcpd", "10.29.10.1:67"),)}, "dhcpd answers on 10.29.10.1:67"),
    ],
)
def test_what_is_loaded_is_compared_too(policy, state, change, drift):
    assert drift in list_drift(policy, replace(state, **change))


def test_order_of_the_loaded_rules_matters(policy, state):
    changed = replace(state, rules=swap(state.rules[-11:]))

    drift = "the rules on wireguard are not the policy's, in its order"
    assert drift in list_drift(policy, changed)


@pytest.mark.parametrize(
    ("change", "drift"),
    [
        ({"has_ipv6": True}, "vtnet1_vlan30 has IPv6"),
        ({"groups": frozenset({"vlan"})}, "vtnet1_vlan30 is not in the group LAB"),
        ({"addresses": frozenset()}, "vtnet1_vlan30 has not the address 10.29.30.1"),
    ],
)
def test_each_lab_device_is_looked_at(policy, state, change, drift):
    device = replace(state.devices["vtnet1_vlan30"], **change)
    changed = replace(state, devices={**state.devices, "vtnet1_vlan30": device})

    assert list_drift(policy, changed) == (drift,)


def test_device_that_joined_the_lab_is_noticed(policy, state):
    extra = {"vtnet2": state.devices["vtnet1_vlan30"]}

    assert list_drift(policy, replace(state, devices=state.devices | extra)) == (
        "vtnet2 is in the group LAB",
    )


@pytest.mark.parametrize(
    "rule",
    [
        "pass in quick on LAB inet from any to any flags S/SA keep state",
        "pass in quick on vtnet1_vlan10 inet proto tcp from any to (self) port = 443 keep state",
        "pass quick on wg0 inet all flags S/SA keep state",
        "pass in quick inet proto tcp from any to any port = 22 flags S/SA keep state",
        "pass in quick on ! vtnet0 inet all flags S/SA keep state",
        "pass in quick on vtnet0 inet from (vtnet0:network) to <LAB_NETS> flags S/SA keep state",
        "pass in quick on LAB inet6 proto tcp from any to any flags S/SA keep state",
        'anchor "somebody" all',
        "match in on vtnet0 inet all rdr-to 10.29.30.40",
    ],
)
def test_way_that_somebody_else_opened_is_found(policy, state, rule):
    changed = replace(state, rules=(*state.rules, LoadedRule(rule, "foreign")))

    assert list_openings(policy, changed) == (f"a rule that is not the policy's: {rule}",)


@pytest.mark.parametrize(
    "rule",
    [
        "block drop in quick on LAB inet proto tcp from any to any port = 445",
        "pass out quick on vtnet0 inet all flags S/SA keep state",
        "pass in quick on vtnet0 inet proto tcp from any to (self) port = 443 keep state",
        "pass in quick on vtnet0 inet proto icmp from any to (vtnet0) keep state",
    ],
)
def test_rule_that_opens_no_way_to_the_lab_is_left_alone(policy, state, rule):
    changed = replace(state, rules=(*state.rules, LoadedRule(rule, "foreign")))

    assert list_openings(policy, changed) == ()


@pytest.mark.parametrize("line", ["nat on vtnet0 inet all -> (vtnet0)", "rdr on vtnet0 inet all"])
def test_translation_is_an_opening(policy, state, line):
    changed = replace(state, nat=(*state.nat, line))

    assert list_openings(policy, changed) == (f"a translation: {line}",)


@pytest.mark.parametrize("address", ["dhcp", ""])
def test_wan_needs_a_fixed_address(state, address):
    with pytest.raises(InstallationError, match="WAN has no fixed address"):
        find_wan(edit(state, Kind.INTERFACE, "wan", ipaddr=address))
