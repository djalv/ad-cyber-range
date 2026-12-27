"""The adapters behind ``adlab doctor``: what Proxmox and the controller say of themselves."""

import json
import os
from datetime import UTC, datetime
from ipaddress import IPv4Network

import pytest

from adlab.engine.ports import ApiFacts, NodeMemory, Route, StorageSpace, TemplateFacts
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
