"""What `adlab gateway` sends to the gateway over SSH, and how it reads the answer."""

import base64
import json
import re
from dataclasses import replace

import pytest

from adlab.engine.gateway_state import Device
from adlab.engine.installer import Action, Change, Item, Kind
from adlab.errors import ProviderError
from adlab.networking.gateway_ssh import SshGateway, parse_state
from adlab.settings import GATEWAY_PROGRAM
from tests.gateway import read_fixture

RULE = Item(Kind.RULE, "Old", {"enabled": "1", "source_not": "1"}, "Old [adlab:here]", "uuid-1")


@pytest.fixture
def ssh(tmp_path, monkeypatch):
    """Put an imitation of ssh in the PATH, which keeps what it was given."""

    def _answer(output="", errors="", code=0):
        (tmp_path / "output").write_text(output)
        (tmp_path / "errors").write_text(errors)
        program = tmp_path / "ssh"
        program.write_text(
            f'#!/bin/sh\necho "$@" > {tmp_path}/arguments\ncat > {tmp_path}/input\n'
            f"cat {tmp_path}/output; cat {tmp_path}/errors >&2; exit {code}\n"
        )
        program.chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
        return tmp_path

    return _answer


def read_request(directory):
    sent = (directory / "input").read_text()
    header, program = sent.split("\n", 1)
    assert program == GATEWAY_PROGRAM.read_text(encoding="utf-8")
    encoded = re.fullmatch(r"<\?php const REQUEST = '([A-Za-z0-9+/=]+)'; \?>", header)[1]
    return json.loads(base64.b64decode(encoded))


@pytest.fixture
def gateway():
    return SshGateway("gw.example.test", GATEWAY_PROGRAM)


def test_state_of_the_real_gateway_is_read(ssh, gateway):
    directory = ssh(json.dumps(read_fixture()))

    state = gateway.read()

    assert read_request(directory) == {"step": "read"}
    arguments = (directory / "arguments").read_text()
    assert arguments.endswith("root@gw.example.test php\n")
    assert "BatchMode=yes" in arguments
    assert "StrictHostKeyChecking=yes" in arguments
    assert state.version == "26.1.6_2"
    assert state.is_filtering
    assert state.tables["LAB_GATEWAYS"] == {"10.29.10.1", "10.29.20.1", "10.29.30.1"}
    assert state.devices["vtnet1_vlan10"] == Device(
        frozenset({"10.29.10.1"}), frozenset({"vlan", "LAB"}), has_ipv6=False
    )
    assert state.devices["lo0"].has_ipv6
    assert ("sshd", "192.168.1.241:22") in state.listeners


def test_rule_goes_by_its_description_without_marks():
    answer = read_fixture()
    for item in answer["items"]:
        if item["comment"] == "adlab: Lab to the Internet":
            item["comment"] += " [adlab:lab-local-01]"

    names = {item.name for item in parse_state(json.dumps(answer)).items if item.kind is Kind.RULE}

    assert {"Lab to the Internet", "No IPv6 in the lab"} <= names


def test_device_whose_ipv6_is_only_unused_has_ipv6():
    answer = read_fixture()
    answer["devices"] = ["vtnet9: flags=1<UP> metric 0", "\tnd6 options=21<PERFORMNUD>"]

    assert parse_state(json.dumps(answer)).devices["vtnet9"].has_ipv6


def test_changes_are_written_in_the_gateways_words(ssh, gateway):
    directory = ssh('{"revision": "1700000000.1"}')
    alias = Item(Kind.ALIAS, "LAB_NETS", {"type": "network"}, "Lab [adlab:here]")
    values = {"enabled": "1", "source_not": ""}

    gateway.write(
        [
            Change(Action.CREATE, alias, None),
            Change(Action.CREATE, replace(RULE, ref=""), None),
            Change(Action.CHANGE, Item(Kind.RULE, "Old", values, RULE.comment, "uuid-1"), RULE),
            Change(Action.ADOPT, RULE, RULE),
            Change(Action.REMOVE, RULE, RULE),
            Change(
                Action.CHANGE,
                Item(Kind.SETTING, "Unbound", {"value": "0"}, ref="Unbound"),
                Item(Kind.SETTING, "Unbound", {"value": "1"}, ref="Unbound"),
            ),
        ]
    )

    comment = "Old [adlab:here]"
    assert read_request(directory) == {
        "step": "write",
        "changes": [
            {
                "kind": "alias",
                "ref": "",
                "fields": {"type": "network", "name": "LAB_NETS"},
                "comment": "Lab [adlab:here]",
            },
            {"kind": "rule", "ref": "", "fields": RULE.values, "comment": comment},
            {"kind": "rule", "ref": "uuid-1", "fields": values, "comment": comment},
            {"kind": "rule", "ref": "uuid-1", "fields": {}, "comment": comment},
            {"kind": "rule", "ref": "uuid-1", "fields": None, "comment": comment},
            {"kind": "setting", "ref": "Unbound", "fields": {"value": "0"}, "comment": None},
        ],
    }


def test_apply_names_the_ways_to_close_and_the_way_back(ssh, gateway):
    directory = ssh('{"revision": "1700000000.1"}')

    assert gateway.apply([], "1699999999.5") == "1700000000.1"

    assert read_request(directory) == {
        "step": "apply",
        "changes": [],
        "savepoint": "1699999999.5",
        "ways": {"ADMIN_OPEN": "10.220.0.2", "RUN_ALLOWED": "10.220.0.10"},
    }


@pytest.mark.parametrize("step", ["confirm", "restore"])
def test_revision_is_named(ssh, gateway, step):
    directory = ssh('{"revision": "1700000000.1"}')

    getattr(gateway, step)("1699999999.5")

    request = read_request(directory)
    assert (request["step"], request["savepoint"]) == (step, "1699999999.5")


def test_configuration_is_fetched_whole(ssh, gateway):
    directory = ssh("<?xml version='1.0'?>\n<opnsense/>\n")

    assert gateway.fetch_config().endswith("<opnsense/>\n")
    assert (directory / "arguments").read_text().endswith("cat /conf/config.xml\n")


def test_half_a_configuration_is_no_backup(ssh, gateway):
    ssh("<?xml version='1.0'?>\n<opnsense><syst")

    with pytest.raises(ProviderError, match="did not give its whole configuration") as caught:
        gateway.fetch_config()
    assert "syst" not in str(caught.value)


def test_unreachable_gateway_is_told_apart_from_one_that_refuses(ssh, gateway):
    ssh(errors="Host key verification failed.", code=255)
    with pytest.raises(ProviderError, match=r"cannot sign in to root@gw.*Host key verification"):
        gateway.read()

    ssh(errors="rule: interface: Option [LAB] not in list.", code=1)
    with pytest.raises(ProviderError, match=r"the gateway refused to write: rule: interface"):
        gateway.write([])


def test_strange_answer_is_an_error(ssh, gateway):
    ssh("Press any key to return to the menu")

    with pytest.raises(ProviderError, match="unexpected answer"):
        gateway.read()


def test_missing_program_is_an_error(monkeypatch, tmp_path, gateway):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(ProviderError, match="cannot run ssh"):
        gateway.read()
