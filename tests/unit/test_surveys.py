"""The adapters behind ``adlab doctor``: what Proxmox and the controller say of themselves."""

import json
import os
from datetime import UTC, datetime
from ipaddress import IPv4Address, IPv4Network

import pytest

from adlab.engine.ports import ApiFacts, NodeMemory, Route, StorageSpace, TemplateFacts, Uplink
from adlab.errors import ProviderError
from adlab.networking.controller import Controller
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.providers.proxmox_survey import ProxmoxSurvey

GIB = 1024**3
STORAGE = {"storage": "local-lvm", "content": "rootdir,images", "active": 1, "enabled": 1}

# What a Proxmox VE 9.3 host answers, without what the engine does not read.
ANSWERS = {
    "/version": {"version": "9.3.1", "release": "9.3"},
    "/access/permissions": {"/pool/adlab": {"VM.Audit": 1, "VM.Clone": 0}, "/vms/9001": {}},
    "/nodes/pve01/status": {
        "memory": {"total": 16 * GIB, "used": 5 * GIB, "free": 9 * GIB, "available": 11 * GIB}
    },
    "/nodes/pve01/storage": [{**STORAGE, "total": 130 * GIB, "avail": 70 * GIB}],
    "/cluster/resources": [
        {"id": "qemu/9001", "node": "pve01", "template": 1, "name": "tpl-ws2022-core-r001"},
        {"id": "qemu/1001", "node": "pve01", "template": 0, "name": "dc01"},
        {"id": "qemu/1002", "node": "pve01", "name": "app01"},
    ],
}


class FakeConnection:
    """An ``http.client`` connection to a host that gives fixed answers, over TLS."""

    reason = "Permission check failed (/nodes/pve01, Sys.Audit)"

    def __init__(self, answers):
        self._answers = answers
        self.sock = self

    def connect(self):
        pass

    def getpeercert(self):
        return {"notAfter": "Jun 22 23:03:50 2028 GMT"}

    def request(self, method, path, _body, _headers):
        assert method == "GET"  # a survey changes nothing
        self._answer = self._answers.get(path.removeprefix("/api2/json").partition("?")[0])
        self.status = 403 if self._answer is None else 200

    def getresponse(self):
        return self

    def read(self):
        return json.dumps({"data": self._answer}).encode()

    def close(self):
        pass


@pytest.fixture
def answers():
    return dict(ANSWERS)


@pytest.fixture
def survey(answers):
    endpoint = "https://PVE01.example.test:8006/"
    return ProxmoxSurvey(ProxmoxApi(endpoint, "a-token", lambda: FakeConnection(answers)))


def test_api_is_described_with_its_certificate(survey):
    assert survey.get_api() == ApiFacts(
        "https://pve01.example.test:8006", "9.3.1", datetime(2028, 6, 22, 23, 3, 50, tzinfo=UTC)
    )


def test_unreachable_host_is_an_error():
    def refuse():
        raise ConnectionRefusedError(111, "Connection refused")

    survey = ProxmoxSurvey(ProxmoxApi("https://pve01.example.test:8006", "a-token", refuse))

    with pytest.raises(ProviderError, match="cannot reach the Proxmox API at pve01"):
        survey.get_api()


def test_certificate_nobody_can_read_is_an_error(survey, monkeypatch):
    monkeypatch.setattr(FakeConnection, "connect", lambda _self: refuse_connection())

    with pytest.raises(ProviderError, match="cannot reach the Proxmox API"):
        survey.get_api()


def refuse_connection():
    raise ConnectionResetError(104, "Connection reset by peer")


def test_rights_are_listed_whether_or_not_they_propagate(survey):
    assert survey.list_rights()["/pool/adlab"] == {"VM.Audit", "VM.Clone"}


def test_memory_is_what_the_node_can_still_give(survey):
    assert survey.get_memory("pve01") == NodeMemory(total_mb=16384, available_mb=11264)


def test_memory_the_token_may_not_read_is_an_error(survey, answers):
    del answers["/nodes/pve01/status"]

    with pytest.raises(ProviderError, match=r"Sys\.Audit"):
        survey.get_memory("pve01")


def test_storage_is_measured(survey):
    expected = StorageSpace(total_gb=130, free_gb=70, accepts_disks=True)

    assert survey.get_storage("pve01", "local-lvm") == expected
    assert survey.get_storage("pve01", "another") is None


@pytest.mark.parametrize("change", [{"active": 0}, {"enabled": 0}, {"content": "iso,vztmpl"}])
def test_storage_that_cannot_take_a_disk_says_so(survey, answers, change):
    answers["/nodes/pve01/storage"] = [{**ANSWERS["/nodes/pve01/storage"][0], **change}]

    assert not survey.get_storage("pve01", "local-lvm").accepts_disks


def test_only_templates_are_listed(survey):
    assert survey.list_templates() == {9001: TemplateFacts("tpl-ws2022-core-r001", "pve01")}


# The controller: stand-ins for ip and wg, which print what $FAKE holds.

FAKE_TOOL = """#!/bin/sh
echo "$0 $*" >> "$FAKE/calls"
cat "$FAKE/{name}.out"
exit $(cat "$FAKE/rc")
"""
ROUTES = [
    {"dst": "default", "gateway": "192.168.1.1", "dev": "eth0", "flags": []},
    {"dst": "10.29.10.0/24", "dev": "wg-adlab", "scope": "link", "flags": []},
    {"dst": "192.0.2.7", "dev": "eth1", "flags": []},
    {"type": "unreachable", "dst": "10.29.0.0/16", "flags": []},
]


@pytest.fixture
def tools(tmp_path, monkeypatch):
    fake = tmp_path / "fake"
    fake.mkdir()
    for name in ("ip", "wg"):
        (fake / name).write_text(FAKE_TOOL.format(name=name))
        (fake / name).chmod(0o755)
        (fake / f"{name}.out").write_text("")
    (fake / "rc").write_text("0")
    monkeypatch.setenv("FAKE", str(fake))
    monkeypatch.setenv("PATH", str(fake), prepend=os.pathsep)
    return fake


def test_routes_name_the_interface_each_network_goes_out_of(tools):
    (tools / "ip.out").write_text(json.dumps(ROUTES))

    assert Controller().list_routes() == (
        Route(IPv4Network("0.0.0.0/0"), "eth0"),
        Route(IPv4Network("10.29.10.0/24"), "wg-adlab"),
        Route(IPv4Network("192.0.2.7/32"), "eth1"),
    )


def test_handshake_age_is_counted_from_now(tools):
    (tools / "wg.out").write_text("a-public-key\t1798355404\n")

    age = Controller(now=lambda: 1798355490.5).get_handshake_age()

    assert age == 86.5
    assert "show wg-adlab latest-handshakes" in (tools / "calls").read_text()


@pytest.mark.parametrize("output", ["", "a-public-key\t0\n"])
def test_gateway_that_never_answered_has_no_age(tools, output):
    (tools / "wg.out").write_text(output)

    assert Controller().get_handshake_age() is None


@pytest.mark.parametrize("ask", [Controller.list_routes, Controller.get_handshake_age])
def test_tool_that_fails_or_talks_nonsense_is_an_error(tools, ask):
    for name in ("ip", "wg"):
        (tools / f"{name}.out").write_text("nonsense")
    with pytest.raises(ProviderError, match="unexpected"):
        ask(Controller())

    (tools / "rc").write_text("1")
    with pytest.raises(ProviderError, match="failed"):
        ask(Controller())


def test_missing_tool_is_an_error(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(ProviderError, match="cannot run ip"):
        Controller().list_routes()


def test_uplink_is_the_way_out_of_the_controller(tools):
    route = {"dst": "192.0.2.1", "gateway": "192.168.1.1", "dev": "eth0", "prefsrc": "192.168.1.9"}
    (tools / "ip.out").write_text(json.dumps([route]))

    assert Controller().get_uplink() == Uplink(
        address=IPv4Address("192.168.1.9"), router=IPv4Address("192.168.1.1")
    )


def test_controller_without_a_way_out_is_an_error(tools):
    (tools / "ip.out").write_text(json.dumps([{"dst": "192.0.2.1", "dev": "lo"}]))

    with pytest.raises(ProviderError, match="no default route"):
        Controller().get_uplink()


def test_gateway_is_the_peer_of_the_tunnel(tools):
    (tools / "wg.out").write_text("a-public-key\t192.168.1.241:51820\n")

    assert Controller().get_gateway_address() == IPv4Address("192.168.1.241")


@pytest.mark.parametrize("output", ["", "a-public-key\t(none)\n"])
def test_tunnel_without_a_peer_address_is_an_error(tools, output):
    (tools / "wg.out").write_text(output)

    with pytest.raises(ProviderError, match="no address for the gateway"):
        Controller().get_gateway_address()


def test_name_is_resolved():
    assert Controller().resolve("localhost") == IPv4Address("127.0.0.1")


def test_name_that_does_not_resolve_is_an_error():
    with pytest.raises(ProviderError, match=r"cannot resolve nowhere\.invalid"):
        Controller().resolve("nowhere.invalid")


def test_resolvers_are_read_from_the_system(tmp_path):
    path = tmp_path / "resolv.conf"
    path.write_text("# a comment\nsearch example.test\nnameserver 192.0.2.1\nnameserver fe80::1\n")

    assert Controller(resolv_conf=path).list_resolvers() == ("192.0.2.1", "fe80::1")
    with pytest.raises(ProviderError, match="cannot read"):
        Controller(resolv_conf=tmp_path / "absent").list_resolvers()


def test_tools_are_listed_with_their_versions(tools):
    outputs = {
        "terraform": "Terraform v1.9.5\non linux_amd64",
        "ansible-playbook": "ansible-playbook [core 2.22.0]\n  python version = 3.13.5",
        "age": "(devel)",
    }
    for name, output in outputs.items():
        (tools / name).write_text(FAKE_TOOL.format(name=name))
        (tools / name).chmod(0o755)
        (tools / f"{name}.out").write_text(output)

    found = Controller().list_tools(["terraform", "ansible-playbook", "age", "no-such-tool"])

    expected = {"terraform": "1.9.5", "ansible-playbook": "2.22.0", "age": "", "no-such-tool": None}
    assert found == expected
    assert "terraform version" in (tools / "calls").read_text()
