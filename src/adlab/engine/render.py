"""Render a compiled run as the files Terraform and Ansible read (spec §4)."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from jinja2 import Environment, PackageLoader, StrictUndefined

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun

INVENTORY_TEMPLATE = "inventory.yml.j2"
OS_FAMILY = "windows"  # every ImageTemplate is a Windows release

_templates = Environment(  # noqa: S701  # the output is YAML, not HTML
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


def render_inventory(run: CompiledRun, run_dir: Path) -> str:
    """Render the Ansible inventory; it refers to the passwords and holds none.

    Args:
        run: The compiled run.
        run_dir: The run's directory on the controller.

    Returns:
        The text of ``inventory.yml``.
    """
    return _templates.get_template(INVENTORY_TEMPLATE).render(run=run, run_dir=str(run_dir))
