"""Rendering a compiled run: the Terraform variables and the Ansible inventory."""

import importlib.util
import json
import re

import jinja2
import pytest
import yaml

from adlab.engine.compiler import compile_run
from adlab.engine.render import render_inventory, render_probe_tfvars, render_tfvars
from adlab.models import FamilyDefinition, Installation, ScenarioManifest
from adlab.settings import REPO_ROOT

STACK = REPO_ROOT / "terraform" / "stacks" / "run"


@pytest.fixture
def run(valid_manifest, valid_family, valid_installation):
    """A compiled AD-01 run."""
    return compile_run(
        "lab-local-01-0001",
        ScenarioManifest.model_validate(valid_manifest),
        FamilyDefinition.model_validate(valid_family),
        Installation.model_validate(valid_installation),
    )


@pytest.fixture(scope="module")
def stack_inventory():
    """The writer `run.sh inventory` uses today: a script beside the stack, not a package."""
    spec = importlib.util.spec_from_file_location("stack_inventory", STACK / "inventory.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _as_stack_outputs(run):
    return {
        vm.name: {
            "ip": str(vm.address.ip),
            "vm_id": vm.vm_id,
            "node": vm.node,
            "role": vm.role,
            "os_family": "windows",
        }
        for vm in run.vms
    }


def test_tfvars_carry_each_vm_as_compiled(run):
    app = next(vm for vm in run.vms if vm.name == "app01")

    tfvars = json.loads(render_tfvars(run))

    assert tfvars["run_id"] == "lab-local-01-0001"
    assert tfvars["dns_domain"] == run.dns_domain
    assert tfvars["dns_servers"] == [str(run.dns_servers[0])]
    assert tfvars["vms"]["app01"] == {
        "role": "app",
        "vm_id": 1002,
        "template_vm_id": 9001,
        "os_family": "windows",
        "vlan_id": 20,
        "ipv4_address": str(app.address),
        "cores": 2,
        "memory_mb": 2560,
        "disk_gb": 60,
        "node_name": "pve01",
    }


def test_tfvars_set_only_what_the_stack_declares(run):
    # Terraform only warns about an undeclared variable, so a typo would go unnoticed.
    declared = (STACK / "variables.tf").read_text(encoding="utf-8")

    tfvars = json.loads(render_tfvars(run))
    probes = json.loads(render_probe_tfvars(run, run.probes, "ssh-ed25519 AAAA"))

    assert {*tfvars, *probes} == set(re.findall(r'^variable "(\w+)"', declared, re.MULTILINE))
    attributes = set(
        re.findall(r"^    (\w+) += (?:string|number|optional)", declared, re.MULTILINE)
    )
    vms = [*tfvars["vms"].values(), *probes["vms"].values()]
    assert all(set(vm) == attributes for vm in vms)


def test_inventory_is_the_one_the_stack_writes(run, stack_inventory, tmp_path):
    expected = stack_inventory.inventory(
        run.run_id, run.dns_domain, _as_stack_outputs(run), tmp_path
    )

    assert yaml.safe_load(render_inventory(run, tmp_path)) == yaml.safe_load(expected)


def read_login(inventory, name, **variables):
    """The account Ansible would log on to a host with, as Ansible works it out."""
    windows = inventory["all"]["children"]["windows"]
    settings = windows["vars"] | windows["hosts"][name]
    known = {
        "adlab_domain": "vega.test",
        "adlab_admin_passwords": {"dc01": "of-dc01", "app01": "of-app01"},
        "groups": {"dc": ["dc01"]},
        **variables,
    }
    environment = jinja2.Environment(undefined=jinja2.StrictUndefined, autoescape=False)  # noqa: S701
    return tuple(
        environment.from_string(settings[key]).render(known)
        for key in ("ansible_user", "ansible_password")
    )


def test_each_host_is_reached_as_its_own_administrator(run, tmp_path):
    inventory = yaml.safe_load(render_inventory(run, tmp_path))

    assert read_login(inventory, "app01") == ("Administrator", "of-app01")


def test_host_whose_password_the_domain_manages_is_reached_as_a_domain_administrator(run, tmp_path):
    # Windows LAPS replaced the password the run knew (ADR-0031).
    inventory = yaml.safe_load(render_inventory(run, tmp_path))
    managed = {"adlab_domain_managed": ["app01"]}

    assert read_login(inventory, "app01", **managed) == ("Administrator@vega.test", "of-dc01")
    assert read_login(inventory, "dc01", **managed) == ("Administrator", "of-dc01")


def test_inventory_quotes_the_run_directory(run, tmp_path):
    run_dir = tmp_path / 'it\'s: a "run" #1'

    inventory = yaml.safe_load(render_inventory(run, run_dir))

    assert inventory["all"]["vars"]["adlab_run_dir"] == str(run_dir)


def test_probe_is_a_small_linux_vm_on_the_address_reserved_for_it(run):
    tfvars = json.loads(render_probe_tfvars(run, run.probes[:1], "ssh-ed25519 AAAA"))

    assert tfvars["run_id"] == "lab-local-01-0001"
    assert tfvars["ssh_public_keys"] == ["ssh-ed25519 AAAA"]
    assert tfvars["vms"] == {
        "probe10": {
            "role": "probe",
            "vm_id": 1010,
            "template_vm_id": 9021,
            "os_family": "linux",
            "vlan_id": 10,
            "ipv4_address": "10.29.10.250/24",
            "cores": 1,
            "memory_mb": 512,
            "disk_gb": 3,
            "node_name": "pve01",
        }
    }
