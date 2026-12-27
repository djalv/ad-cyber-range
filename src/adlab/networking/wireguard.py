"""The student's side of the tunnel (networking/wireguard/README.md)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Collection
    from ipaddress import IPv4Network

    from adlab.engine.ports import TunnelEndpoint

STUDENT_INTERFACE = "10.220.0.10/32"
KEY_PATH = "/etc/wireguard/adlab.key"
KEEPALIVE_SECONDS = 25


def render_student_config(endpoint: TunnelEndpoint, networks: Collection[IPv4Network]) -> str:
    """Render the file ``wg-quick`` reads on the student's machine.

    Args:
        endpoint: The gateway.
        networks: The run's networks; nothing else goes through the tunnel.

    Returns:
        The configuration. It names the file of the private key and never holds it.
    """
    return f"""\
# Save as /etc/wireguard/adlab.conf, with your private key in {KEY_PATH} (mode 600).
# Then: sudo wg-quick up adlab
[Interface]
Address = {STUDENT_INTERFACE}
PostUp = wg set %i private-key {KEY_PATH}

[Peer]
PublicKey = {endpoint.public_key}
Endpoint = {endpoint.address}
AllowedIPs = {", ".join(map(str, networks))}
PersistentKeepalive = {KEEPALIVE_SECONDS}
"""
