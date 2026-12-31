"""What a run was deployed as, read back from its own directory."""

from __future__ import annotations

import json
from dataclasses import dataclass
from ipaddress import IPv4Interface
from typing import TYPE_CHECKING

from adlab.engine.addressing import SEGMENT_VLANS
from adlab.engine.contract import RunScope
from adlab.engine.render import render_tfvars
from adlab.engine.runs import TFVARS_FILE
from adlab.errors import RunError

if TYPE_CHECKING:
    from pathlib import Path

    from adlab.engine.compiler import CompiledRun


@dataclass(frozen=True)
class RunDefinition:
    """A run's machines, networks and domain."""

    scope: RunScope
    domain: str


def load_definition(run_dir: Path) -> RunDefinition:
    """Read what a run was deployed as; its confidential files must be open.

    Args:
        run_dir: The run's directory.

    Returns:
        The definition.

    Raises:
        RunError: If it cannot be read.
    """
    path = run_dir / TFVARS_FILE
    try:
        definition = json.loads(path.read_text(encoding="utf-8"))
        addresses = {
            name: IPv4Interface(vm["ipv4_address"]) for name, vm in definition["vms"].items()
        }
        vlans = {vm["vlan_id"]: addresses[name].network for name, vm in definition["vms"].items()}
        domain = str(definition["dns_domain"])
    except (OSError, ValueError, KeyError) as exc:
        msg = f"cannot read the run's definition, {path}"
        raise RunError(msg) from exc
    scope = RunScope(
        hosts={name: address.ip for name, address in addresses.items()},
        networks={
            segment.value: vlans[vlan] for segment, vlan in SEGMENT_VLANS.items() if vlan in vlans
        },
    )
    return RunDefinition(scope, domain)


def require_same_definition(run: CompiledRun, run_dir: Path) -> None:
    """Refuse to go on with a run that would be compiled into something else today.

    Args:
        run: The run, compiled again.
        run_dir: Its directory; its confidential files must be open.

    Raises:
        RunError: If the repository or the installation file changed what it is.
    """
    path = run_dir / TFVARS_FILE
    if path.exists() and path.read_text(encoding="utf-8") != render_tfvars(run):
        msg = (
            f"run '{run.run_id}': its definition has changed since it was deployed (the "
            "repository or the installation file); destroy it and deploy it again"
        )
        raise RunError(msg)
