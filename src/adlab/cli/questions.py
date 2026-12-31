"""The questions of ``adlab init``: what only the operator knows about the installation."""

from __future__ import annotations

from ipaddress import IPv4Address
from typing import TYPE_CHECKING

import typer

from adlab.cli.output import console
from adlab.service import (
    InstallationAnswers,
    Proposal,
    ProtectedMachine,
    SuggestedMachine,
    suggest_answers,
)

if TYPE_CHECKING:
    from collections.abc import Sequence


def ask_installation(proposal: Proposal | None = None) -> InstallationAnswers:
    """Ask for the values of the installation file; none of them is a secret.

    Args:
        proposal: What was discovered, which becomes the default answers.

    Returns:
        The answers.
    """
    console.print("No password or token is asked for: they stay in the secret store.\n")
    default = suggest_answers(proposal)
    return InstallationAnswers(
        installation_id=typer.prompt("Installation id", default=default.installation_id),
        endpoint=typer.prompt("Proxmox address, as https://HOST:8006", default=default.endpoint),
        node=typer.prompt("Node name, as Proxmox shows it", default=default.node),
        ram_gb=typer.prompt(
            "RAM the node's system sees, in GiB (free -g)", type=float, default=default.ram_gb
        ),
        reserved_gb=typer.prompt(
            "RAM kept for Proxmox, the gateway and the controller, in GiB",
            type=float,
            default=default.reserved_gb,
        ),
        templates={
            image: typer.prompt(f"VM ID of the {image} template", type=int, default=vm_id)
            for image, vm_id in default.templates.items()
        },
        probe_template=typer.prompt(
            "VM ID of the containment probe's template", type=int, default=default.probe_template
        ),
        protected=_ask_machines(default.machines),
    )


def _ask_machines(suggested: Sequence[SuggestedMachine]) -> tuple[ProtectedMachine, ...]:
    console.print("\nMachines no run may ever reach, each with a TCP port it answers on.")
    machines = [_ask_machine(item.name, item.port, item.address) for item in suggested]
    while name := typer.prompt("Another machine (empty if none)", default="", show_default=False):
        machines.append(_ask_machine(name))
    return tuple(machines)


def _ask_machine(
    name: str, port: int | None = None, address: IPv4Address | None = None
) -> ProtectedMachine:
    address = typer.prompt(f"Address of the {name}", type=IPv4Address, default=address)
    return ProtectedMachine(name, address, typer.prompt("  its port", type=int, default=port))
