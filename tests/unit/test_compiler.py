"""Scenario compiler: manifest + family + installation -> one deterministic, placeable run."""

import json
from datetime import timedelta
from ipaddress import ip_interface

import pytest

from adlab.engine.compiler import compile_run
from adlab.errors import CapacityError, CompileError
from adlab.models import FamilyDefinition, Installation, Placement, ScenarioManifest
from adlab.settings import REPO_ROOT

RUN_ID = "lab-local-01-0001"
EXAMPLE = REPO_ROOT / "terraform" / "stacks" / "run" / "examples" / "ad-01.tfvars.json"


@pytest.fixture
def build(valid_manifest, valid_family, valid_installation):
    """Compile the (possibly changed) documents."""

    def _build(placement=Placement.single):
        return compile_run(
            RUN_ID,
            ScenarioManifest.model_validate(valid_manifest),
            FamilyDefinition.model_validate(valid_family),
            Installation.model_validate(valid_installation),
            placement,
        )

    return _build


# ── what the run contains ───────────────────────────────────────────────────────────────


def test_run_matches_the_pilot_definition_except_for_its_addresses(build):
    pilot = json.loads(EXAMPLE.read_text(encoding="utf-8"))

    run = build()

    assert run.dns_domain == pilot["dns_domain"]
    assert {
        vm.name: (vm.role, vm.vm_id, vm.template_vm_id, vm.vlan_id, vm.memory_mb, vm.disk_gb)
        for vm in run.vms
    } == {
        name: tuple(
            vm[key]
            for key in ("role", "vm_id", "template_vm_id", "vlan_id", "memory_mb", "disk_gb")
        )
        for name, vm in pilot["vms"].items()
    }


def test_domain_controller_is_the_dns_server(build):
    run = build()

    dc = next(vm for vm in run.vms if vm.role == "dc")
    assert run.dns_servers == (dc.address.ip,)


def test_run_has_a_probe_per_segment_beside_its_own_vms(build):
    run = build()

    assert [probe.vlan_id for probe in run.probes] == [10, 20, 30]
    assert {probe.vm_id for probe in run.probes}.isdisjoint(vm.vm_id for vm in run.vms)


# ── determinism ─────────────────────────────────────────────────────────────────────────


def test_same_seed_gives_the_same_run(build):
    assert build() == build()


def test_other_seed_gives_other_names_and_addresses(build, valid_manifest):
    first = build()
    valid_manifest["seed"] += 1

    second = build()

    assert first.dns_domain != second.dns_domain
    assert [vm.address for vm in first.vms] != [vm.address for vm in second.vms]


@pytest.mark.parametrize("seed", range(40))
def test_addresses_are_usable_hosts_of_their_segment(build, valid_manifest, valid_family, seed):
    # Every VM in one segment: the case where two seeds' picks can collide.
    for vm in valid_family["vms"].values():
        vm["segment"] = "LAB-SERVER"
    valid_family["segments"] = ["LAB-SERVER"]
    valid_family["vms"] |= {f"srv{n:02}": valid_family["vms"]["app01"] for n in range(2, 5)}
    valid_family["vms"] = {name: {**vm, "memory_gb": 1} for name, vm in valid_family["vms"].items()}
    valid_manifest["topology"]["vm_budget"] = 6
    valid_manifest["seed"] = seed

    addresses = [vm.address for vm in build().vms]

    assert len(set(addresses)) == 6
    assert {address.network for address in addresses} == {ip_interface("10.29.20.0/24").network}
    # .1 is the gateway, .250 the G2 probe (docs/network-plan.md).
    assert all(10 <= address.ip.packed[3] <= 199 for address in addresses)


# ── capacity ────────────────────────────────────────────────────────────────────────────


def test_load_follows_the_ram_budget_sheet(build):
    (load,) = build().loads

    assert (load.node, load.needed_mb) == ("pve01", 8704)
    assert load.available_mb == 10393  # 15.5 GiB - 3.8 reserved - 10% of 15.5: 10.15 GiB


def test_run_that_does_not_fit_says_what_is_missing(build, valid_family):
    valid_family["vms"]["dc01"]["memory_gb"] = 4  # 10.5 GiB on a node with 10.15

    with pytest.raises(CapacityError, match="pve01 needs 10752 MiB and has 10393: 359 MiB short"):
        build()


# ── what cannot be compiled ─────────────────────────────────────────────────────────────


def test_family_of_another_scenario_is_rejected(build, valid_family):
    valid_family["family"] = "AD-02"

    with pytest.raises(CompileError, match="AD-02"):
        build()


def test_family_over_the_manifest_budget_is_rejected(build, valid_manifest):
    valid_manifest["topology"]["vm_budget"] = 2

    with pytest.raises(CompileError, match=r"3 VMs.*budget of 2"):
        build()


def test_node_without_the_template_is_rejected(build, valid_installation):
    del valid_installation["resources"]["nodes"][0]["templates"]["win11-ent"]

    with pytest.raises(CompileError, match="pve01 has no win11-ent template"):
        build()


@pytest.mark.parametrize("placement", [Placement.distributed, Placement.blue_green])
def test_unsupported_placement_is_rejected(build, placement):
    with pytest.raises(CompileError, match=placement.value):
        build(placement)


# ── estimate ────────────────────────────────────────────────────────────────────────────


def test_estimate_of_the_measured_run_is_the_measurement(build):
    assert build().estimated_time == timedelta(minutes=31)


def test_estimate_grows_with_users_and_members(build, valid_manifest, valid_family):
    valid_manifest["identity"]["user_count"] = 35
    valid_manifest["topology"]["vm_budget"] = 4
    valid_family["vms"]["app02"] = {**valid_family["vms"]["app01"], "memory_gb": 1}

    assert build().estimated_time == timedelta(minutes=31 + 3 + 1)
