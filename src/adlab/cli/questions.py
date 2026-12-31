"""The questions of ``adlab init``: what only the operator knows about the installation."""

from __future__ import annotations

from ipaddress import IPv4Address
from typing import TYPE_CHECKING

import typer

from adlab.cli.output import console
from adlab.service import STUDENT_TUNNEL, InstallationAnswers, Proposal, ProtectedMachine

if TYPE_CHECKING:
    from collections.abc import Sequence

# Every installation has these; gate G2 tries each one from inside the lab.
MACHINES = (
    ("home router", 80),
    ("hypervisor", 8006),
    ("controller", 22),
    ("gateway WAN", 443),
    (STUDENT_TUNNEL.name, STUDENT_TUNNEL.port),
)
DEFAULT_RESERVED_GB = 3.8  # Proxmox 1.8, OPNsense 1.5 and the controller 0.5 (ADR-0019)
# Every image's first release, which adlab install builds if the host has none.
DEFAULT_TEMPLATES = {"ws2022-core": 9001, "win11-ent": 9011}
DEFAULT_PROBE = 9021


def ask_installation(proposal: Proposal | None = None) -> InstallationAnswers:
    """Ask for the values of the installation file; none of them is a secret.

    Args:
        proposal: What was discovered, which becomes the default answers. What it lacks has none,
            except an image, which can still be built.

    Returns:
        The answers.
    """
    console.print("No password or token is asked for: they stay in the secret store.\n")
    templates = {**DEFAULT_TEMPLATES, **(proposal.templates if proposal else {})}
    probe = proposal.probe_template if proposal else None
    return InstallationAnswers(
        installation_id=typer.prompt("Installation id", default="lab-local-01"),
        endpoint=typer.prompt(
            "Proxmox address, as https://HOST:8006", default=proposal and proposal.endpoint
        ),
        node=typer.prompt("Node name, as Proxmox shows it", default=proposal and proposal.node),
        ram_gb=typer.prompt(
            "RAM the node's system sees, in GiB (free -g)",
            type=float,
            default=proposal and proposal.ram_gb,
        ),
        reserved_gb=typer.prompt(
            "RAM kept for Proxmox, the gateway and the controller, in GiB",
            type=float,
            default=DEFAULT_RESERVED_GB,
        ),
        templates={
            image: typer.prompt(
                f"VM ID of the {image} template", type=int, default=templates[image]
            )
            for image in DEFAULT_TEMPLATES
        },
        probe_template=typer.prompt(
            "VM ID of the containment probe's template", type=int, default=probe or DEFAULT_PROBE
        ),
        protected=_ask_machines(proposal.protected if proposal else (STUDENT_TUNNEL,)),
    )


def _ask_machines(found: Sequence[ProtectedMachine]) -> tuple[ProtectedMachine, ...]:
    addresses = {machine.name: machine.address for machine in found}
    console.print("\nMachines no run may ever reach, each with a TCP port it answers on.")
    machines = [_ask_machine(name, port, addresses.get(name)) for name, port in MACHINES]
    while name := typer.prompt("Another machine (empty if none)", default="", show_default=False):
        machines.append(_ask_machine(name))
    return tuple(machines)


def _ask_machine(
    name: str, port: int | None = None, address: IPv4Address | None = None
) -> ProtectedMachine:
    address = typer.prompt(f"Address of the {name}", type=IPv4Address, default=address)
    return ProtectedMachine(name, address, typer.prompt("  its port", type=int, default=port))
