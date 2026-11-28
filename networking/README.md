# Networking — containment (VPN + firewall)

The **VPN authenticates** the student; the **firewall enforces the trust boundary**. The tunnel
does not turn the student machine into a trusted device and does not replace the lab's egress
block. The gateway belongs to the infrastructure plane and is never part of the target set.

- `wireguard/` — the tunnel as built on day 10 (instance, peers, keys, ADMIN_PATH) and the shape
  of a student peer (split tunnel to the run's segments).
- `opnsense/` — the gateway as built (days 8–10) and the scripts that configure it: default deny,
  no run→LAN/gateway/Internet path, IPv4 **and** IPv6 blocked, NTP from the gateway.

Mandatory release gates G2a–G2f live in [`../docs/acceptance-gates.md`](../docs/acceptance-gates.md):
no CIDR overlap, revoked identity cannot connect, out-of-scope egress blocked, no admin surface
reachable, kill switch holds on failure, and clean reconciliation after destroy.

> Alternative backends (Tailscale P1, Headscale P2) are planned; WireGuard is the P0 reference.
> Status: **built** on the Basic profile's host (days 8–10) with the PHP scripts in `opnsense/`;
> the engine takes over through the OPNsense API in M1.
