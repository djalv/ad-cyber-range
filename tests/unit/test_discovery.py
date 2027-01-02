"""Discovering a Proxmox host and the controller, and what the wizard proposes from it."""

import copy
import json
import re
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path

import pytest
from typer.testing import CliRunner

from adlab import service
from adlab.cli.main import app
from adlab.discovery.proxmox import ProxmoxDiscovery
from adlab.engine.ports import NodeMemory, Route, TemplateFacts, Uplink
from adlab.errors import ProviderError
from adlab.preflight import Verdict
from adlab.preflight.platform import TESTED_TOOLS
from adlab.providers.proxmox_api import ProxmoxApi
from adlab.settings import REPO_ROOT
from tests.helpers import flat

NOON = datetime(2026, 12, 27, 12, tzinfo=UTC)
ENDPOINT = "https://pve01.example.test:8006"
# Recorded from pve01 on 2026-12-27; only the fields named here were kept.
RECORDED = json.loads(
    (Path(__file__).parents[1] / "fixtures/proxmox-9.3.json").read_text(encoding="utf-8")
)
STATUS = "/nodes/pve01/status"
NETWORK = "/nodes/pve01/network"
VMS = "/cluster/resources?type=vm"


class FakeConnection:
    """An ``http.client`` connection that answers what was recorded, and refuses the rest."""

    reason = "Permission check failed"

    def __init__(self, answers, requests):
        self._answers = answers
        self._requests = requests

    def request(self, method, path, body, _headers):
        self._requests.append((method, body))
        self._answer = self._answers.get(path.removeprefix("/api2/json"))
        self.status = 403 if self._answer is None else 200

    def getresponse(self):
        return self

    def getheader(self, name):
        assert name == "Date"
        return "Sun, 27 Dec 2026 12:00:02 GMT"

    def read(self):
        return json.dumps({"data": self._answer}).encode()

    def close(self):
        pass


@pytest.fixture
def answers():
    return copy.deepcopy(RECORDED)


@pytest.fixture
def requests():
    return []


@pytest.fixture
def host(answers, requests):
    api = ProxmoxApi(ENDPOINT, "a-token", lambda: FakeConnection(answers, requests))
    return ProxmoxDiscovery(api, now=lambda: NOON)


class FakeController:
    """The controller of a finished installation; ``errors`` names what it cannot tell."""

    def __init__(self):
        self.errors = set()
        self.routes = (
            Route(IPv4Network("0.0.0.0/0"), "eth0"),
            Route(IPv4Network("192.0.2.0/24"), "eth0"),
            Route(IPv4Network("10.29.10.0/24"), "wg-adlab"),
        )
        self.tools = dict(TESTED_TOOLS)

    def _tell(self, name, answer):
        if name in self.errors:
            raise ProviderError(f"cannot tell the {name}")
        return answer

    def list_routes(self):
        return self._tell("routes", self.routes)

    def get_uplink(self):
        return self._tell("uplink", Uplink(IPv4Address("192.0.2.240"), IPv4Address("192.0.2.1")))

    def get_gateway_address(self):
        return self._tell("tunnel", IPv4Address("192.0.2.241"))

    def get_handshake_age(self):
        return self._tell("tunnel", 30.0)

    def resolve(self, host_name):
        assert host_name == "pve01.example.test"
        return self._tell("name", IPv4Address("192.0.2.50"))

    def list_resolvers(self):
        return self._tell("resolvers", ("192.0.2.1",))

    def list_tools(self, names):
        assert set(names) == set(TESTED_TOOLS)
        return self._tell("tools", self.tools)


@pytest.fixture
def controller():
    return FakeController()


class FakeGateway:
    """The API of a gateway that lets nobody in."""

    def list_open_ways(self):
        return ()


@pytest.fixture
def propose(host, controller):
    return lambda: service.propose_installation(host, controller, FakeGateway)


def verdicts(proposal):
    return {check.name: check for step in proposal.steps for check in step.checks}


# ── the host ────────────────────────────────────────────────────────────────────────────


def test_host_is_described(host):
    facts = host.describe_host()

    assert (facts.endpoint, facts.version, facts.clock_offset_seconds) == (ENDPOINT, "9.3.1", 2)
    assert facts.pools == {"adlab"}
    (node,) = facts.nodes
    assert (node.name, node.is_online, node.cores) == ("pve01", True, 4)
    assert node.memory == NodeMemory(total_mb=15914, available_mb=12040)
    (storage,) = node.storages
    assert (storage.name, storage.kind, storage.space.accepts_disks) == (
        "local-lvm",
        "lvmthin",
        True,
    )
    assert round(storage.space.free_gb, 1) == 70.1
    (bridge,) = node.bridges
    assert (bridge.name, bridge.is_vlan_aware, bridge.addresses, bridge.ports) == (
        "vmbr1",
        True,
        (),
        (),
    )
    assert facts.templates[9001] == TemplateFacts("tpl-ws2022-core-r001", "pve01")


def test_discovery_only_reads(host, requests):
    host.describe_host()

    assert len(requests) > 5
    assert set(requests) == {("GET", None)}


def test_what_the_token_may_not_read_is_left_open(host, answers):
    del answers[STATUS]

    (node,) = host.describe_host().nodes

    assert (node.cores, node.memory) == (None, None)
    assert node.storages


def test_node_that_is_off_is_not_asked(host, answers):
    answers["/nodes"].append({"node": "pve02", "status": "offline"})

    away = host.describe_host().nodes[1]

    assert (away.name, away.is_online, away.memory, away.storages) == ("pve02", False, None, ())


def test_bridge_shows_the_nodes_addresses_in_its_vlans(host, answers):
    answers[NETWORK] += [
        {"iface": "vmbr1.10", "type": "vlan", "vlan-raw-device": "vmbr1", "cidr": "10.29.10.9/24"},
        {"iface": "vmbr0", "type": "bridge", "bridge_ports": "nic0", "address": "192.0.2.50"},
    ]

    lab, home = host.describe_host().nodes[0].bridges

    assert lab.addresses == ("10.29.10.9/24",)
    assert (home.addresses, home.ports, home.is_vlan_aware) == (("192.0.2.50",), ("nic0",), False)


@pytest.mark.parametrize("path", ["/version", "/nodes", "/nodes/pve01/storage", VMS])
def test_host_that_refuses_the_rest_is_an_error(host, answers, path):
    del answers[path]

    with pytest.raises(ProviderError, match=re.escape(path.partition("?")[0])):
        host.describe_host()


def test_nonsense_is_an_error(host, answers):
    answers["/nodes"] = "nonsense"

    with pytest.raises(ProviderError, match="unexpected answer"):
        host.describe_host()


# ── what is proposed ────────────────────────────────────────────────────────────────────


def test_finished_installation_is_proposed_as_it_is(propose):
    proposal = propose()

    assert [step.name for step in proposal.steps] == [
        "provider",
        "discovery",
        "resources",
        "network",
        "access",
        "firewall",
    ]
    assert {check.verdict for check in verdicts(proposal).values()} == {Verdict.PASS}
    assert (proposal.endpoint, proposal.node, proposal.ram_gb) == (ENDPOINT, "pve01", 15.5)
    assert proposal.templates == {"ws2022-core": 9001, "win11-ent": 9011}
    assert proposal.probe_template == 9021
    assert [(host.name, str(host.address), host.port) for host in proposal.protected] == [
        ("home router", "192.0.2.1", 80),
        ("hypervisor", "192.0.2.50", 8006),
        ("controller", "192.0.2.240", 22),
        ("gateway WAN", "192.0.2.241", 443),
        ("student tunnel", "10.220.0.10", 22),
    ]


def test_gateway_that_does_not_exist_yet_holds_nothing_up(host, controller):
    """On a new host it is installed after the rest."""

    def _open():
        raise ProviderError("OPNSENSE_URL is not set")

    proposal = service.propose_installation(host, controller, _open)

    check = verdicts(proposal)["gateway api"]
    assert (check.verdict, check.detail) == (Verdict.UNKNOWN, "OPNSENSE_URL is not set")
    assert "networking/opnsense/README.md" in check.fix
    assert proposal.node == "pve01"


def test_newest_release_of_an_image_is_proposed(propose, answers):
    newer = {"id": "qemu/9002", "node": "pve01", "name": "tpl-ws2022-core-r002", "template": 1}
    answers[VMS].insert(0, newer)

    assert propose().templates["ws2022-core"] == 9002


@pytest.mark.parametrize(
    ("change", "name", "verdict"),
    [
        (lambda a: a["/version"].update(version="8.4.1"), "proxmox version", Verdict.FAIL),
        (lambda a: a["/version"].update(version="9.4.0"), "proxmox version", Verdict.WARN),
        (
            lambda a: a["/nodes"].append({"node": "pve02", "status": "offline"}),
            "topology",
            Verdict.FAIL,
        ),
        (lambda a: a["/nodes"][0].update(status="offline"), "node", Verdict.FAIL),
        (lambda a: a["/pools"].clear(), "pool", Verdict.FAIL),
        (lambda a: a["/nodes/pve01/storage"].clear(), "storage", Verdict.FAIL),
        (lambda a: a.pop(STATUS), "cpu", Verdict.UNKNOWN),
        (lambda a: a.pop(STATUS), "memory", Verdict.UNKNOWN),
        (lambda a: a[VMS].pop(1), "templates", Verdict.FAIL),
        (lambda a: a[NETWORK].pop(), "lab bridge", Verdict.FAIL),
        (lambda a: a[NETWORK][2].update(bridge_vlan_aware=0), "lab bridge", Verdict.FAIL),
        (lambda a: a[NETWORK][2].update(bridge_ports="nic0"), "lab bridge", Verdict.FAIL),
        (lambda a: a[NETWORK][2].update(cidr="10.29.10.9/24"), "lab bridge", Verdict.FAIL),
    ],
)
def test_host_that_is_not_ready_is_judged(propose, answers, change, name, verdict):
    change(answers)

    check = verdicts(propose())[name]

    assert check.verdict is verdict
    assert check.detail
    assert check.fix


def test_nothing_is_proposed_for_what_was_not_found(propose, answers):
    del answers[STATUS]
    answers[VMS] = [vm for vm in answers[VMS] if "win11" not in vm["name"]]

    proposal = propose()

    assert proposal.ram_gb is None
    assert proposal.templates == {"ws2022-core": 9001}


def test_cluster_gets_no_proposal_of_a_node(propose, answers):
    answers["/nodes"].append({"node": "pve02", "status": "offline"})

    assert propose().node is None


@pytest.mark.parametrize(
    ("fact", "name", "machine"),
    [
        ("routes", "address plan", None),
        ("uplink", None, "home router"),
        ("uplink", None, "controller"),
        ("name", "dns", "hypervisor"),
        ("tunnel", "tunnel", "gateway WAN"),
        ("resolvers", "dns", None),
        ("tools", "tools", None),
    ],
)
def test_what_the_controller_cannot_tell_is_unknown(propose, controller, fact, name, machine):
    controller.errors.add(fact)

    proposal = propose()

    if name:
        assert verdicts(proposal)[name].verdict is Verdict.UNKNOWN
        assert f"cannot tell the {fact}" in verdicts(proposal)[name].detail
    assert machine not in [host.name for host in proposal.protected]


@pytest.mark.parametrize("network", ["10.0.0.0/8", "10.29.20.0/24", "10.220.0.0/16"])
def test_route_over_the_lab_or_the_vpn_is_a_conflict(propose, controller, network):
    controller.routes += (Route(IPv4Network(network), "eth1"),)

    check = verdicts(propose())["address plan"]

    assert check.verdict is Verdict.FAIL
    assert f"{network} goes out eth1" in check.detail


def test_first_installation_has_no_route_to_the_lab_yet(propose, controller):
    controller.routes = controller.routes[:2]

    assert verdicts(propose())["address plan"].verdict is Verdict.PASS


def test_protected_machine_inside_the_lab_is_a_conflict(propose, controller, monkeypatch):
    inside = Uplink(IPv4Address("10.29.0.240"), IPv4Address("10.29.0.1"))
    monkeypatch.setattr(controller, "get_uplink", lambda: inside)

    check = verdicts(propose())["address plan"]

    assert check.verdict is Verdict.FAIL
    assert "home router (10.29.0.1)" in check.detail


@pytest.mark.parametrize(
    ("tools", "verdict", "detail"),
    [
        ({"terraform": None}, Verdict.FAIL, "missing: terraform"),
        ({"terraform": "1.14.0"}, Verdict.WARN, "terraform 1.14.0 (tested with 1.9.5)"),
        ({"age": ""}, Verdict.WARN, "age of an unknown version (tested with 1.2.1)"),
    ],
)
def test_tools_are_compared_with_the_tested_ones(propose, controller, tools, verdict, detail):
    controller.tools |= tools

    check = verdicts(propose())["tools"]

    assert check.verdict is verdict
    assert detail in check.detail


def test_tested_tools_are_those_of_the_support_matrix():
    matrix = (REPO_ROOT / "docs/support-matrix.md").read_text(encoding="utf-8")

    for name in ("terraform", "ansible-playbook", "age", "wg"):
        assert TESTED_TOOLS[name] in matrix


def test_clock_that_drifts_is_noticed(answers, controller):
    connection = FakeConnection(answers, [])
    late = ProxmoxDiscovery(
        ProxmoxApi(ENDPOINT, "a-token", lambda: connection), now=lambda: NOON - timedelta(minutes=2)
    )

    check = verdicts(service.propose_installation(late, controller))["clock"]

    assert check.verdict is Verdict.WARN
    assert "122 s" in check.detail


# ── adlab init ──────────────────────────────────────────────────────────────────────────

runner = CliRunner()


@pytest.fixture
def discovered(monkeypatch, host, controller, tmp_path):
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(tmp_path / "installation.yaml"))
    original = service.propose_installation
    monkeypatch.setattr(
        "adlab.service.propose_installation", lambda: original(host, controller), raising=True
    )
    return tmp_path / "installation.yaml"


@pytest.mark.usefixtures("discovered")
def test_init_proposes_what_it_found():
    result = runner.invoke(app, ["init"], input="\n" * 19 + "y\n")

    assert result.exit_code == 0, result.output
    text = flat(result.output)
    for expected in ("proxmox version", "address: 192.0.2.50", "ram_gb: 15.5", "9021"):
        assert expected in text


def test_init_has_no_default_for_what_it_did_not_find(discovered, answers):
    del answers[STATUS]

    result = runner.invoke(app, ["init"], input="\n\n\n15.5\n" + "\n" * 15 + "y\n")

    assert "ram_gb: 15.5" in discovered.read_text(encoding="utf-8"), result.output
    assert "memory: UNKNOWN" in flat(result.output)


def test_init_offers_the_first_release_of_an_image_nobody_built(discovered, answers):
    answers[VMS] = []

    result = runner.invoke(app, ["init"], input="\n" * 19 + "y\n")

    text = discovered.read_text(encoding="utf-8")
    assert "templates: FAIL no release of" in flat(result.output)
    assert "run adlab install" in flat(result.output)
    assert [vm_id for vm_id in ("9001", "9011", "9021") if vm_id not in text] == []


def test_init_still_asks_when_there_is_no_host_to_ask(monkeypatch, tmp_path):
    monkeypatch.setenv("ADLAB_INSTALLATION_FILE", str(tmp_path / "installation.yaml"))

    result = runner.invoke(app, ["init"], input="lab-home-01\n")

    assert "Nothing was discovered: PROXMOX_VE_ENDPOINT is not set" in flat(result.output)
    assert "Proxmox address" in result.output
