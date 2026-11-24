# Networking — containment (VPN + firewall)

The **VPN authenticates** the student; the **firewall enforces the trust boundary**. The tunnel
does not turn the student machine into a trusted device and does not replace the lab's egress
block. The gateway belongs to the infrastructure plane and is never part of the target set.

- `wireguard/` — reference WireGuard configuration (per-run peer, split-tunnel to scoped CIDRs).
- `opnsense/` — reference OPNsense policy: default-deny, no run→LAN/gateway/Internet path,
  IPv4 **and** IPv6 blocked, internal DNS/NTP only.

Mandatory release gates G2a–G2f live in [`../docs/acceptance-gates.md`](../docs/acceptance-gates.md):
no CIDR overlap, revoked identity cannot connect, out-of-scope egress blocked, no admin surface
reachable, kill switch holds on failure, and clean reconciliation after destroy.

> Alternative backends (Tailscale P1, Headscale P2) are planned; WireGuard is the P0 reference.
> Status: **reference stubs** (M0). Automated via the community OPNsense Ansible collection in M1.
