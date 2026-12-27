"""The rules of ``adlab doctor``: what the platform must be before a run is built on it."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Network

import pytest

from adlab.engine.ports import ApiFacts, NodeMemory, Route, StorageSpace, TemplateFacts
from adlab.models import Installation
from adlab.preflight import Verdict
from adlab.preflight.platform import (
    check_api,
    check_gateway,
    check_memory,
    check_rights,
    check_routes,
    check_storage,
    check_templates,
    check_tunnel,
)

NOW = datetime(2026, 12, 27, 12, tzinfo=UTC)
API = ApiFacts("https://pve01.example.test:8006", "9.3.1", NOW + timedelta(days=500))
RIGHTS = {
    "/pool/adlab": frozenset(
        {
            "Pool.Audit",
            "VM.Allocate",
            "VM.Audit",
            "VM.Clone",
            "VM.Config.CDROM",
            "VM.Config.CPU",
            "VM.Config.Cloudinit",
            "VM.Config.Disk",
            "VM.Config.HWType",
            "VM.Config.Memory",
            "VM.Config.Network",
            "VM.Config.Options",
            "VM.GuestAgent.Audit",
            "VM.PowerMgmt",
        }
    ),
    "/storage/local-lvm": frozenset({"Datastore.AllocateSpace", "Datastore.Audit"}),
    "/sdn/zones/localnetwork/vmbr1": frozenset({"SDN.Audit", "SDN.Use"}),
    "/nodes/pve01": frozenset({"Sys.Audit"}),
}
TEMPLATES = {
    9001: TemplateFacts("tpl-ws2022-core-r001", "pve01"),
    9011: TemplateFacts("tpl-win11-ent-r001", "pve01"),
    9021: TemplateFacts("tpl-probe-debian-r001", "pve01"),
}
ROUTES = (
    Route(IPv4Network("0.0.0.0/0"), "eth0"),
    Route(IPv4Network("192.168.1.0/24"), "eth0"),
    *(Route(IPv4Network(f"10.29.{vlan}.0/24"), "wg-adlab") for vlan in (10, 20, 30)),
)


@pytest.fixture
def installation(valid_installation):
    return Installation.model_validate(valid_installation)


@pytest.fixture
def target(installation):
    return installation.deployment.targets[0]


@pytest.fixture
def node(installation):
    return installation.resources.nodes[0]


def test_api_with_a_valid_certificate_passes(target):
    finding = check_api(target, API, NOW)

    assert finding == (Verdict.PASS, "Proxmox VE 9.3.1, certificate valid until 2028-05-10")


def test_certificate_about_to_expire_warns(target):
    expiring = replace(API, certificate_end=NOW + timedelta(days=5))

    finding = check_api(target, expiring, NOW)

    assert finding.verdict is Verdict.WARN
    assert "2027-01-01" in finding.detail


def test_credentials_of_another_host_fail(target):
    """Terraform would build the lab where the installation file does not say."""
    finding = check_api(target, replace(API, endpoint="https://pve02.example.test:8006"), NOW)

    assert finding.verdict is Verdict.FAIL
    assert "pve02.example.test" in finding.detail


def test_exact_rights_pass(target):
    assert check_rights(target, RIGHTS).verdict is Verdict.PASS


@pytest.mark.parametrize("path", ["/pool/adlab", "/storage/local-lvm"])
def test_missing_right_fails_and_is_named(target, path):
    right = max(RIGHTS[path])

    finding = check_rights(target, {**RIGHTS, path: RIGHTS[path] - {right}})

    assert finding == (Verdict.FAIL, f"missing: {right} on {path}")


def test_missing_bridge_right_fails(target):
    rights = {path: held for path, held in RIGHTS.items() if not path.startswith("/sdn")}

    finding = check_rights(target, rights)

    assert finding.verdict is Verdict.FAIL
    assert "SDN.Use on /sdn/zones/localnetwork/vmbr1" in finding.detail


@pytest.mark.parametrize(
    ("path", "right"),
    [
        ("/storage/local-lvm", "Datastore.Allocate"),
        ("/nodes/pve01", "Sys.Modify"),
        ("/", "VM.Audit"),
        ("/sdn/zones/localnetwork/vmbr0", "SDN.Use"),
    ],
)
def test_right_beyond_the_need_warns(target, path, right):
    held = RIGHTS.get(path, frozenset()) | {right}

    finding = check_rights(target, {**RIGHTS, path: held})

    assert finding == (Verdict.WARN, f"more than it needs: {right} on {path}")


def test_rights_a_guest_inherits_from_the_pool_are_not_extra(target):
    inherited = {"/vms/9001": RIGHTS["/pool/adlab"], "/vms/1001": frozenset({"VM.Config.Disk"})}

    assert check_rights(target, {**RIGHTS, **inherited}).verdict is Verdict.PASS


def test_enough_free_memory_passes(node):
    finding = check_memory(node, NodeMemory(total_mb=15914, available_mb=12046))

    assert finding == (Verdict.PASS, "11.8 of 15.5 GiB available")


def test_memory_the_node_does_not_have_fails(node):
    """The engine would admit runs that do not fit."""
    finding = check_memory(node, NodeMemory(total_mb=8000, available_mb=6000))

    assert finding.verdict is Verdict.FAIL
    assert "declares 15.5 GiB" in finding.detail


def test_memory_that_something_else_uses_warns(node):
    finding = check_memory(node, NodeMemory(total_mb=15914, available_mb=6000))

    assert finding == (Verdict.WARN, "5.9 GiB available; a run may take 10.1")


def test_storage_with_room_passes(target):
    finding = check_storage(target, StorageSpace(130.3, 70.1, accepts_disks=True), 20)

    assert finding == (Verdict.PASS, "local-lvm has 70.1 of 130.3 GiB free")


def test_storage_almost_full_warns(target):
    finding = check_storage(target, StorageSpace(130, 25, accepts_disks=True), 20)

    assert finding.verdict is Verdict.WARN
    assert finding.detail == "local-lvm has 19% free; keep 20% at least"


def test_storage_obeys_the_installations_own_limit(target):
    space = StorageSpace(130, 45, accepts_disks=True)

    assert check_storage(target, space, 40).verdict is Verdict.WARN


@pytest.mark.parametrize("space", [None, StorageSpace(130, 70, accepts_disks=False)])
def test_storage_that_holds_no_disks_fails(target, space):
    assert check_storage(target, space, 20).verdict is Verdict.FAIL


def test_release_templates_pass_by_id_and_revision(node):
    finding = check_templates(node, TEMPLATES)

    assert finding.verdict is Verdict.PASS
    assert finding.detail == (
        "tpl-ws2022-core-r001 (9001), tpl-win11-ent-r001 (9011), tpl-probe-debian-r001 (9021)"
    )


@pytest.mark.parametrize(
    ("vm_id", "facts", "problem"),
    [
        (9001, None, "9001 (ws2022-core) is not a template"),
        (9021, None, "9021 (probe-debian) is not a template"),
        (9001, TemplateFacts("tpl-win11-ent-r001", "pve01"), "9001 is tpl-win11-ent-r001"),
        (9011, TemplateFacts("tpl-win11-ent-base", "pve01"), "9011 is tpl-win11-ent-base"),
        (9001, TemplateFacts("tpl-ws2022-core-r001", "pve02"), "9001 (ws2022-core) is not"),
    ],
)
def test_wrong_or_missing_template_fails(node, vm_id, facts, problem):
    found = {**TEMPLATES, vm_id: facts}
    if facts is None:
        del found[vm_id]

    finding = check_templates(node, found)

    assert finding.verdict is Verdict.FAIL
    assert problem in finding.detail


def test_gateway_that_answers_passes_and_says_what_is_open():
    assert check_gateway(()) == (Verdict.PASS, "answers; no way into the lab is open")
    assert check_gateway(("RUN_ALLOWED",)) == (Verdict.PASS, "answers; open now: RUN_ALLOWED")


def test_tunnel_that_shook_hands_lately_passes():
    finding = check_tunnel(86.2)

    assert finding == (Verdict.PASS, "the gateway answered 86 s ago")


@pytest.mark.parametrize("age", [None, 181])
def test_tunnel_without_a_recent_handshake_fails(age):
    assert check_tunnel(age).verdict is Verdict.FAIL


def test_lab_routed_only_into_the_tunnel_passes():
    finding = check_routes(ROUTES)

    assert finding.verdict is Verdict.PASS
    assert "10.29.10.0/24, 10.29.20.0/24, 10.29.30.0/24" in finding.detail


@pytest.mark.parametrize("network", ["10.29.40.0/24", "10.0.0.0/8", "10.220.0.0/24"])
def test_another_network_that_overlaps_the_lab_or_the_tunnel_fails(network):
    finding = check_routes((*ROUTES, Route(IPv4Network(network), "eth1")))

    assert finding.verdict is Verdict.FAIL
    assert f"{network} goes out eth1" in finding.detail


def test_lab_without_a_route_into_the_tunnel_fails():
    """Its traffic would leave by the default route, towards the home network."""
    finding = check_routes(ROUTES[:2])

    assert finding.verdict is Verdict.FAIL
    assert "wg-adlab" in finding.detail
