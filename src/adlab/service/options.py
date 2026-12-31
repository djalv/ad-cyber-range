"""What an installation can be made of, and what this version supports of it (spec §13.6).

An option nobody implemented is shown with its status, and an interface may not offer it as a
choice. The names are those of ``schemas/installation.schema.json``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Option:
    """One answer to a question of the wizard.

    Attributes:
        name: As the installation file writes it.
        note: What it is, or what it waits for.
    """

    name: str
    label: str
    note: str
    is_supported: bool = False


TOPOLOGIES = (
    Option("standalone", "One Proxmox node", "tested on Proxmox VE 9", is_supported=True),
    Option("cluster", "A Proxmox cluster", "planned, see ADR-0024"),
    Option("multi-cluster", "Several Proxmox clusters", "planned"),
    Option("aws", "AWS", "planned, see ADR-0037"),
)
ACCESS_WAYS = (
    Option("local", "From the local network, through WireGuard", "tested", is_supported=True),
    Option("remote", "From the Internet", "planned"),
)
FIREWALL_MODES = (
    Option("managed", "An OPNsense of its own, which adlab manages", "tested", is_supported=True),
    Option("existing", "A firewall you already have", "never certified"),
)
