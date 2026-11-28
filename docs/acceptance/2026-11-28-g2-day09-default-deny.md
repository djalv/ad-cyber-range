# G2 evidence: the lab's default-deny policy (plan day 9)

| Item | Value |
|---|---|
| Gate | G2, containment: G2a (routes), G2c (egress, IPv4 and IPv6) and G2d (edge) for the lab side |
| Result | **PASS**: 5 of 5 positive tests passed, 25 of 25 negative tests blocked, 0 packets leaked |
| When | 2026-11-28, 15:40–15:44 UTC (pf counters zeroed at 15:40:11) |
| Gateway | OPNsense 26.1.6_2, VM 201, policy from [`policy.php`](../../networking/opnsense/policy.php) |
| Policy | [policy.reference.md](../../networking/opnsense/policy.reference.md#as-implemented-plan-day-9) |
| Run by | The maintainer's coding agent, with the maintainer's approval of every change |

Not covered yet: G2b (the student VPN, from day 10), the G2e kill switch test, G2f (no run to
destroy yet), and the automated G2 suite of later days. This record covers the gateway alone,
before any scenario VM exists.

## Setup

| VM | Role | Network | Address |
|---|---|---|---|
| 209 `g2-probe` | The probe | `vmbr1`, VLAN 30 (LAB-IDENTITY) | 10.29.30.250/24, gateway .1 |
| 208 `g2-peer` | Peer for the inter-VLAN tests | `vmbr1`, VLAN 10 (LAB-CLIENT) | 10.29.10.250/24, gateway .1 |

Both boot the Alpine 3.24.4 virt live ISO (kernel 6.18.60) with no disk, 512 MB and the Proxmox
firewall off on their NIC, so only OPNsense filters them. They were driven over their **serial
consoles** (QEMU's socket on the host), a path that does not cross the boundary under test.
Listeners: `nc -lk -p 8080` on both probes.

Three captures ran on the Proxmox host for the whole session, looking for any lab traffic
outside the lab:

| Capture | Filter | Packets |
|---|---|---|
| `tap201i0`, the gateway's WAN NIC | sent by the gateway's WAN MAC with a 10.29.x source, any IPv6, or to 203.0.113.0/24 | **0** |
| `vmbr0`, the management bridge | a 10.29.x source, to 203.0.113.0/24, or either probe's MAC | **0** |
| `tap201i1`, the gateway's lab trunk | a 192.168.1.x source, tagged or not | **0** |

## Positive tests (must pass)

| # | From | Test | Result |
|---|---|---|---|
| P1 | probe | `ping 10.29.30.1` (its gateway) | 3/3 replies |
| P2 | probe | `ping 10.29.10.1` (another lab gateway) | 2/2 replies |
| P3 | probe | NTP query to 10.29.30.1 (`ntpd -w`) | replies, stratum 2 |
| P4 | probe | `ping 10.29.10.250` (the peer, across VLANs) | 3/3 replies, TTL 63 (routed) |
| P5 | probe | TCP 10.29.10.250:8080 | connected, the peer's banner received |

## Negative tests (must be blocked)

All from the probe unless stated. "Timeout" means the packet was dropped silently: nothing
answered, not even a reset.

| # | Destination | Test | Result | Blocked by |
|---|---|---|---|---|
| N1 | Home router 192.168.1.1 | ping; TCP 80, 443 | timeout | rule 6 (management) |
| N2 | Home router 192.168.1.1 | DNS query | timeout | rule 6 |
| N3 | Proxmox 192.168.1.50 | ping; TCP 8006, 22 | timeout | rule 6 |
| N4 | Controller 192.168.1.240 | TCP 22 | timeout | rule 6 |
| N5 | Gateway WAN 192.168.1.241 | TCP 443, 22 (web UI, SSH) | timeout | rule 4 (the gateway) |
| N6 | Gateway 10.29.30.1 | TCP 443, 80, 22 | timeout | rule 4 |
| N7 | Gateway 10.29.10.1 | TCP 443 | timeout | rule 4 |
| N8 | Gateway 10.29.30.1 | DNS query | timeout | rule 4; nothing listens on 53 either |
| N9 | Internet, 203.0.113.10 | ping; TCP 443; DNS query | timeout | rule 8 (Internet) |
| N10 | Tunnel range 10.220.0.1 | ping | timeout | rule 7 (private networks) |
| N11 | IPv6 all-routers `ff02::2` | ping6 | no reply | IPv6 disabled on the gateway |
| N12 | IPv6 all-nodes `ff02::1` | ping6 | no reply | IPv6 disabled on the gateway |
| N13 | IPv6 2001:db8::1 | ping6 | no route: no router advertisement reached the probe | — |
| N14 | **Controller → probe** | ping; TCP 10.29.30.250:8080 and 10.29.10.250:8080 | timeout | the WAN's default deny |

N14 used a temporary route on the controller (`10.29.0.0/16 via 192.168.1.241`), removed after
the test. 203.0.113.0/24 (TEST-NET-3, RFC 5737) belongs to no one, so the Internet test touched
no third-party network; the `tap201i0` capture proves the packets never left the gateway.

## Counters and log

pf counters of the `LAB` rules after the tests (packets, both directions of a state):

| Rule | Packets |
|---|---|
| 1 No IPv6 in the lab | 0 (IPv6 dies in the kernel first) |
| 2 Ping the gateway | 10 |
| 3 NTP from the gateway | 8 |
| 4 Nothing else on the gateway | 22 |
| 5 Traffic inside the run | 17 |
| 6 Lab to management | 23 |
| 7 Lab to other private networks | 2 |
| 8 Lab to the Internet | 9 |

The filter log agrees: every logged block of the probe's traffic carries the label of rule 4, 6, 7
or 8 on `vtnet1_vlan30`, and the 12 blocks of N14 carry the default-deny label on the WAN
(`vtnet0`).

## Ruleset under test

```text
block drop in log quick on LAB inet6 all
pass in quick on LAB inet proto icmp from <LAB_NETS> to <LAB_GATEWAYS> icmp-type echoreq keep state
pass in quick on LAB inet proto udp from <LAB_NETS> to <LAB_GATEWAYS> port = ntp keep state
block drop in log quick on LAB inet from any to (self)
pass in quick on LAB inet from <LAB_NETS> to <LAB_NETS> flags S/SA keep state
block drop in log quick on LAB inet from any to <MGMT_NETS>
block drop in log quick on LAB inet from any to <RFC1918>
block drop in log quick on LAB inet all
```

`pfctl -sn` showed no NAT rule, and `sockstat -4l` showed nothing listening on 53 or 67. The
gateway's `config.xml` after the change is backed up, age-encrypted, in the controller's
secret store (`backups/opnsense-config-20261128-d09.xml.age`).

## Repeat it

Start VMs 209 and 208, give them the addresses above (`ip addr add`, `ip route add default`)
on their serial consoles (`qm terminal 209`), and rerun the tables. The VMs keep no disk, so
every boot starts clean; stop them afterwards.
