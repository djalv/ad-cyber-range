"""Containment adapters: the VPN (WireGuard) and the external firewall (OPNsense).

The gateway belongs to the infrastructure plane and is never part of the target set.
Adapters implement the common backend contract: prepare / authorize / export / verify /
revoke / health (spec §13.3). They do not open administrative interfaces to the student.
"""
