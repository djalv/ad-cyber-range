"""Render a compiled run as the files Terraform and Ansible read (spec §4)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from jinja2 import Environment, PackageLoader, StrictUndefined

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun
    from adlab.engine.probes import Probe

INVENTORY_TEMPLATE = "inventory.yml.j2"
OS_FAMILY = "windows"  # every ImageTemplate is a Windows release
PROBE_HARDWARE = {"cores": 1, "memory_mb": 512, "disk_gb": 3}  # the probe template's own

templates = Environment(  # noqa: S701  # the output is YAML or Markdown, not HTML
    loader=PackageLoader("adlab.engine"),
    undefined=StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
    keep_trailing_newline=True,
)


def render_tfvars(run: CompiledRun) -> str:
    """Render the variables of the Terraform stack ``terraform/stacks/run``.

    Args:
        run: The compiled run.

    Returns:
        The text of ``run.auto.tfvars.json``.
    """
    document = {
        "run_id": run.run_id,
        "dns_domain": run.dns_domain,
        "dns_servers": [str(server) for server in run.dns_servers],
        "vms": {
            vm.name: {
                "role": vm.role,
                "vm_id": vm.vm_id,
                "template_vm_id": vm.template_vm_id,
                "os_family": OS_FAMILY,
                "vlan_id": vm.vlan_id,
                "ipv4_address": str(vm.address),
                "cores": vm.cores,
                "memory_mb": vm.memory_mb,
                "disk_gb": vm.disk_gb,
                "node_name": vm.node,
            }
            for vm in run.vms
        },
    }
    return json.dumps(document, indent=2) + "\n"


def render_probe_tfvars(run: CompiledRun, probes: Iterable[Probe], public_key: str) -> str:
    """Render the same stack's variables for a run's containment probes.

    Args:
        run: The run they belong to.
        probes: The probes.
        public_key: The SSH key they trust.

    Returns:
        The text of the probes' own ``run.auto.tfvars.json``.
    """
    document = {
        "run_id": run.run_id,
        "dns_domain": run.dns_domain,
        "ssh_public_keys": [public_key],
        "vms": {
            probe.name: {
                "role": "probe",
                "vm_id": probe.vm_id,
                "template_vm_id": probe.template_vm_id,
                "os_family": "linux",
                "vlan_id": probe.vlan_id,
                "ipv4_address": str(probe.address),
                **PROBE_HARDWARE,
                "node_name": probe.node,
            }
            for probe in probes
        },
    }
    return json.dumps(document, indent=2) + "\n"


def render_inventory(run: CompiledRun, run_dir: Path) -> str:
    """Render the Ansible inventory; it refers to the passwords and holds none.

    Args:
        run: The compiled run.
        run_dir: The run's directory on the controller.

    Returns:
        The text of ``inventory.yml``.
    """
    return templates.get_template(INVENTORY_TEMPLATE).render(run=run, run_dir=str(run_dir))
