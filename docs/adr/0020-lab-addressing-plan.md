# ADR 0020 — The lab addressing plan

- **Status:** Accepted
- **Date:** 2026-11-26
- **Deciders:** Platform maintainer

## Context

The home LAN, which is also the management network, is 192.168.1.0/24: the router at .1 and
the Proxmox server at .50 on `vmbr0`. The lab segments live on the isolated `vmbr1` behind
OPNsense, and students reach them through a WireGuard split tunnel (ADR-0005).

The architecture's example segmentation (specification §2.3) used 172.29.x.0/24. The first
weekly review found that 172.29.0.0/16 sits inside **Docker's default address pools**:
172.17.0.0/16 to 172.31.0.0/16, then 192.168.0.0/16 in /20 blocks. Docker is installed on the
development laptop and is common on Kali and on controllers. A Docker network allocated in
172.29.x would capture traffic the split tunnel routes to the lab, or the tunnel's routes
would cut the containers off.

## Considered alternatives

- **Keep 172.29.x and pin Docker's `default-address-pools`** on every machine that runs Docker.
  It works, but only while every client stays configured; one forgotten machine breaks routing
  silently.
- **Move the lab out of 172.16.0.0/12** (chosen).

## Decision

| Segment | CIDR | VLAN | Gateway |
|---|---|---|---|
| LAB-CLIENT | 10.29.10.0/24 | 10 | 10.29.10.1 |
| LAB-SERVER | 10.29.20.0/24 | 20 | 10.29.20.1 |
| LAB-IDENTITY | 10.29.30.0/24 | 30 | 10.29.30.1 |
| LAB-DMZ | 10.29.40.0/24 | 40 | 10.29.40.1 |
| LAB-TELEMETRY | 10.29.50.0/24 | 50 | 10.29.50.1 (reserved; unused in the Basic profile) |
| WireGuard tunnel | 10.220.0.0/24 | — | OPNsense .1, admin peer .2, student peer .10 |

- The **third octet is the VLAN ID**, so a capture or a firewall rule names its segment.
- Gateways are the OPNsense VLAN interfaces, always `.1`.
- Management stays on the home LAN. The controller LXC and the OPNsense WAN get static
  addresses outside the router's DHCP pool, recorded in `docs/network-plan.md` on plan day 6.
- **No lab or tunnel range may overlap** the home LAN, Docker's default pools or any VPN used
  on the student station or the controller. The preflight (plan day 44) checks the
  controller's routes for conflicts.

## Consequences

- (+) No collision with Docker's defaults on any client, without per-machine configuration.
- (+) One /16 holds every segment, so the firewall alias `LAB_NETS` is a single network.
- (−) A corporate VPN that routes all of 10.0.0.0/8 would conflict. Do not run both at once;
  the preflight reports it.
- (−) The specification's example table in §2.3 is superseded by this ADR. The reference
  configuration, the Terraform defaults and the plan use 10.29.x.
- Gates: G2 (containment) tests these ranges; G2d still requires the host to have no address on
  `vmbr1`.
