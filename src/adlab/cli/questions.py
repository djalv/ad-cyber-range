"""The questions of ``adlab init``: what only the operator knows about the installation."""

from __future__ import annotations

import os
from ipaddress import IPv4Address

import typer

from adlab.cli.output import console
from adlab.service import InstallationAnswers, ProtectedMachine

# Every installation has these; gate G2 tries each one from inside the lab.
MACHINES = (("home router", 80), ("hypervisor", 8006), ("controller", 22), ("gateway WAN", 443))
DEFAULT_RESERVED_GB = 3.8  # Proxmox 1.8, OPNsense 1.5 and the controller 0.5 (ADR-0019)
DEFAULT_TEMPLATES = {"ws2022-core": 9001, "win11-ent": 9011}  # packer/BUILDS.md
DEFAULT_PROBE = 9021


def ask_installation() -> InstallationAnswers:
    """Ask for the values of the installation file; none of them is a secret.

    Returns:
        The answers.
    """
    console.print("No password or token is asked for: they stay in the secret store.\n")
    return InstallationAnswers(
        installation_id=typer.prompt("Installation id", default="lab-local-01"),
        endpoint=typer.prompt(
            "Proxmox address, as https://HOST:8006", default=os.environ.get("PROXMOX_VE_ENDPOINT")
        ),
        node=typer.prompt("Node name, as Proxmox shows it"),
        ram_gb=typer.prompt("RAM the node's system sees, in GiB (free -g)", type=float),
        reserved_gb=typer.prompt(
            "RAM kept for Proxmox, the gateway and the controller, in GiB",
            type=float,
            default=DEFAULT_RESERVED_GB,
        ),
        templates={
            image: typer.prompt(f"VM ID of the {image} template", type=int, default=vm_id)
            for image, vm_id in DEFAULT_TEMPLATES.items()
        },
        probe_template=typer.prompt(
            "VM ID of the containment probe's template", type=int, default=DEFAULT_PROBE
        ),
        protected=_ask_machines(),
    )


def _ask_machines() -> tuple[ProtectedMachine, ...]:
    console.print("\nMachines no run may ever reach, each with a TCP port it answers on.")
    machines = [_ask_machine(name, port) for name, port in MACHINES]
    while name := typer.prompt("Another machine (empty if none)", default="", show_default=False):
        machines.append(_ask_machine(name))
    return tuple(machines)


def _ask_machine(name: str, port: int | None = None) -> ProtectedMachine:
    address = typer.prompt(f"Address of the {name}", type=IPv4Address)
    return ProtectedMachine(name, address, typer.prompt("  its port", type=int, default=port))
