# Network plan

The lab's networks as built, following [ADR-0020](./adr/0020-lab-addressing-plan.md) (ranges) and
[ADR-0019](./adr/0019-basic-profile-16gb.md) (hardware and roles). Update this page whenever an
address, a bridge or a VLAN changes.

```text
 Home LAN / management  192.168.1.0/24  (the ISP also announces IPv6 by SLAAC)
 ├── router              .1     DNS and default gateway
 ├── laptop              DHCP   development OS (the maintainer's workstation)
 ├── Windows PC           DHCP   hosts the Kali student-station VM (bridged NIC); day 12
 ├── Windows PC          DHCP   optional development machine
 └── pve01               .50    Proxmox VE, vmbr0 on the USB 1 Gb/s adapter
      │
      ├── vmbr0  (VLAN-aware, management)
      │    ├── adlab-ctl   LXC 200   .240   controller: adlab, Terraform, Ansible, tokens, state
      │    └── OPNsense    VM 201    .241   WAN of the containment gateway (day 8)
      │                                │
      │                                │ LAN trunk (tagged VLANs)
      └── vmbr1  (VLAN-aware, no physical port, no host address)
           ├── VLAN 10  LAB-CLIENT     10.29.10.0/24   gateway .1
           ├── VLAN 20  LAB-SERVER     10.29.20.0/24   gateway .1
           ├── VLAN 30  LAB-IDENTITY   10.29.30.0/24   gateway .1
           ├── VLAN 40  LAB-DMZ        10.29.40.0/24   (reserved)
           └── VLAN 50  LAB-TELEMETRY  10.29.50.0/24   (reserved, unused in the Basic profile)

 WireGuard on the OPNsense WAN (192.168.1.241, UDP 51820): 10.220.0.0/24
   .1 OPNsense · .2 admin peer (the controller) · .10 student peer (Kali)
```

## WireGuard

Built on day 10 ([as built](../networking/wireguard/README.md)). The instance `adlab` (`wg0`)
listens on the gateway's WAN, reachable from the home LAN only. The controller's tunnel
`wg-adlab` is up from boot and routes only the three lab /24s, but reaches nothing until
ADMIN_PATH is opened. The `student` peer belongs to Kali from day 12 — a Kali VM on the Windows
PC (bridged to the home LAN), not the laptop dual boot first planned (ADR-0019 update 2026-12-24).

## Static addresses

| Address | Host | Notes |
|---|---|---|
| 192.168.1.1 | Home router | DNS and gateway for management |
| 192.168.1.50 | `pve01` (Proxmox) | `vmbr0`; FQDN `pve01.neto-lab.lan` |
| 192.168.1.240 | `adlab-ctl` (LXC 200) | Controller; reserved in the router's DHCP |
| 192.168.1.241 | OPNsense WAN (VM 201) | Created on day 8; reserved in the router's DHCP |
| 10.29.x.10–199 | A run's VMs | The compiler picks each address from the scenario's seed (`adlab.engine.addressing`) |
| 10.29.30.250 | `g2-probe` (VM 209), VLAN 30 | G2 probe; `.250` is reserved for test VMs on every lab VLAN |
| 10.29.10.250 | `g2-peer` (VM 208), VLAN 10 | Peer for the probe's inter-VLAN tests |
| 10.29.x.250 | A run's containment probes | They exist only while gate G2 runs (ADR-0028); keep 208 and 209 off during a deployment |

## Bridges

| Bridge | Port | Host address | Purpose |
|---|---|---|---|
| `vmbr0` | USB adapter `enx00e04c444028` | 192.168.1.50/24 | Management and the home LAN |
| `vmbr1` | none | **none**, IPv4 or IPv6 (`ipv6-addrgen off`) | Lab trunk behind OPNsense only |

`vmbr1` has no address of any kind, so nothing in the lab can reach the hypervisor through it:
the precondition of gate G2d. Check it with `ip -br a` (no address on `vmbr1`) and
`ip -d link show vmbr1` (`addrgenmode none`). [`lab-bridge.sh`](../scripts/lab-bridge.sh) creates it on a
new host. The onboard port (`nic0`) is unused.

## Proxmox IDs

| Range | Use |
|---|---|
| 100–199 | The maintainer's own VMs (not part of the lab) |
| 200–209 | Permanent lab infrastructure: 200 `adlab-ctl`, 201 OPNsense, 208 `g2-peer` and 209 `g2-probe` (diskless G2 test VMs, stopped between tests) |
| 1000+ | Scenario VMs, created and destroyed by the engine: 1001 to 1005 a run's own, 1000 + VLAN its containment probes |
| 9000–9099 | Image templates built by Packer. WS2022 Core: 9000 the updated base (never cloned by runs), 9000 + N its release rN (9001 = `tpl-ws2022-core-r001`). Windows 11 Enterprise: 9010 the base, 9010 + N its release rN (9011 = `tpl-win11-ent-r001`). Linux probe: 9020 + N (9021 = `tpl-probe-debian-r001`) |

## Firewalls

- **Datacenter** (`cluster.fw`): inbound DROP; management (8006, 22, consoles) and ping only
  from the `management` IPSet, which is the home LAN by the maintainer's choice
  ([guide](./guides/proxmox-host.md#datacenter-firewall)).
- **Controller** (`200.fw`): inbound DROP; SSH and ping only from the `management` IPSet.
- **The controller is IPv4-only.** The home router does not return IPv6 traffic to it (its SYNs
  leave the uplink and no SYN-ACK comes back, while the laptop's IPv6 works), and a half-working
  IPv6 made Python clients hang before falling back to IPv4. `adlab-ipv4-only.service` applies
  `disable_ipv6` at boot, because `systemd-sysctl` does not run inside an LXC.
- **Gateway** (OPNsense, [as built](../networking/opnsense/README.md)): management (443, 22) only on
  its WAN address, from the home LAN; IPv6 not allowed.
- **Lab boundary**: OPNsense, default deny since day 9: the lab reaches only itself and the
  gateway's ping and NTP; no NAT, no DNS or DHCP on the gateway
  ([policy](../networking/opnsense/policy.reference.md),
  [G2 evidence](./acceptance/2026-11-28-g2-day09-default-deny.md)).
- **Tunnel**: since day 10, the student reaches the run that is open to them and the controller reaches SSH, WinRM
  and ping on the lab only while ADMIN_PATH is open; no peer reaches the gateway, another peer,
  management or the Internet ([N-01 evidence](./acceptance/2026-11-28-n01-day10-wireguard.md)).

## Overlap check (2026-11-26)

No lab or tunnel range overlaps the home LAN (192.168.1.0/24), Docker's default pools
(172.17.0.0/16 to 172.31.0.0/16 and 192.168.0.0/16) or any VPN on the laptop (none configured).
The lab is IPv4-only; OPNsense disables IPv6 on the lab interfaces on day 8. Repeat this check
when a machine gains a VPN or a container network.
