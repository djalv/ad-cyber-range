# N-01 evidence: the WireGuard tunnel and its two peers (plan day 10)

| Item | Value |
|---|---|
| Test | N-01 (a peer reaches the lab; not the LAN, the gateway UI or Proxmox), with G2c/G2d for the tunnel |
| Result | **PASS**: 11 positive tests passed, 38 negative tests blocked, 0 packets leaked |
| When | 2026-11-28, 21:33–21:42 UTC |
| Gateway | OPNsense 26.1.6_2: instance `adlab` (`wg0`) from [`wireguard.php`](../../networking/opnsense/wireguard.php), rules from [`policy.php`](../../networking/opnsense/policy.php) |
| Policy | [The tunnel](../../networking/opnsense/policy.reference.md#the-tunnel) |
| Run by | The maintainer's coding agent, with the maintainer's approval of every change |

Not covered: revoking a peer (G2b, N-02: day 38), the kill switch test (G2e), and the real
student station, which takes over the `student` peer on day 12.

## Setup

| Client | Peer | Where | Routes into the tunnel |
|---|---|---|---|
| Admin | `admin-controller`, 10.220.0.2 | `wg-adlab` on the controller, as built | the three lab /24s |
| Student (throwaway) | `student`, 10.220.0.10 | `wg-student`, moved into its own network namespace on the controller | **everything**: `0.0.0.0/0`, then also `::/0` |

The student client was a test fixture. Its key pair was generated in memory (`wg genkey | wg set
wg-student private-key /dev/stdin`) and never written to disk. Inside its namespace the tunnel
was the only interface, so every packet it sent went through the gateway. It routed all traffic
into the tunnel on purpose, to show that the gateway's rules hold whatever the client does. The
namespace and its key were destroyed after the tests; the `student` peer keeps a public key with
no private key until day 12 replaces it.

Targets: the G2 probes of [day 9](./2026-11-28-g2-day09-default-deny.md), 209 at 10.29.30.250 and
208 at 10.29.10.250, with `nc` listeners on 22, 5985, 5986 and 8080 (209) and 8080 (208). The
same three captures as on day 9 ran on the host, now also matching 10.220.0.0/24 sources:

| Capture | Packets |
|---|---|
| `tap201i0`, the gateway's WAN: a 10.29.x or 10.220.x source, IPv6, or to 203.0.113.0/24 | **0** |
| `vmbr0`, the management bridge: the same sources, or either probe's MAC | **0** |
| `tap201i1`, the lab trunk: a 192.168.1.x source | **0** |

## Student peer (everything routed into the tunnel)

| # | Test | Result |
|---|---|---|
| S1 | ping 10.29.30.250; TCP 8080 and 22 on it | replies; both banners received |
| S2 | ping 10.29.10.250; TCP 8080 on it | replies; banner received |
| S3 | the gateway: ping 10.220.0.1 and 10.29.30.1; TCP 443 and 22 on those and on 192.168.1.241 | timeout (rule 2) |
| S4 | home router 192.168.1.1: ping; TCP 80, 53 | timeout (rule 7) |
| S5 | Proxmox 192.168.1.50: TCP 8006, 22; controller 192.168.1.240: TCP 22 | timeout (rule 7) |
| S6 | the admin peer 10.220.0.2: ping | timeout (rule 6) |
| S7 | reserved segment 10.29.40.250 (outside `RUN_SCOPE`): ping; TCP 445 | timeout (rule 8) |
| S8 | Internet 203.0.113.10 (TEST-NET-3): ping; TCP 443 | timeout (rule 8) |
| S9 | IPv6 into the tunnel: fd00:220::1, 2001:db8::1 | no reply: WireGuard drops it, the peer has no IPv6 allowed IP |

Its own DNS lookups (to the home router, through the tunnel) timed out as well; the TCP tests were
repeated with `nc -n` so that every result is the connection itself.

## Admin peer and ADMIN_PATH

| # | ADMIN_PATH | Test | Result |
|---|---|---|---|
| A1 | off | ping 10.29.30.250; TCP 22, 5985 on it | timeout (rule 8) |
| A2 | on | ping 10.29.30.250 and 10.29.10.250 | replies |
| A3 | on | TCP 22 and 5985 on 10.29.30.250 | banners received |
| A4 | on | TCP 8080 on 10.29.30.250 and 10.29.10.250 (not an admin port) | timeout |
| A5 | on | the gateway 10.29.30.1: TCP 22, 443 | timeout (rule 2) |
| A6 | on | **the student claims 10.220.0.2**: ping and TCP 22 to 10.29.30.250 from that source | timeout; **0** packets from 10.220.0.2 on the lab trunk and **0** replies at the controller, against 3 packets for a real admin ping (control) |
| A7 | on → off | a session echoing one line a second through 10.29.30.250:5986, ADMIN_PATH closed mid-way | the echo stops: `admin-path.php off` killed the controller's 2 states |
| A8 | off | ping 10.29.30.250; TCP 22 | timeout |

ADMIN_PATH was off when the tests ended (`admin-path.php status`).

## Lab → tunnel

| # | From the probe | Result |
|---|---|---|
| L1 | ping 10.220.0.10 and 10.220.0.2; TCP 9000 on .10 and 22 on .2 | timeout (LAB rule 7) |
| L2 | ping 10.220.0.1 (the gateway's tunnel address) | timeout (LAB rule 4) |

No listener ran on the peers for L1. A connection that got through would still have been
answered: by an echo reply, or a TCP reset from the closed port.

## Log

pf counters reset whenever the ruleset reloads, and `admin-path.php` reloads it, so the filter
log is the record here. Blocks logged during the tests, by rule:

| Interface | Rule | Blocks |
|---|---|---|
| `wg0` | 2 Nothing on the gateway from the tunnel | 40 |
| `wg0` | 6 Tunnel peer to peer | 2 |
| `wg0` | 7 Tunnel to management | 37 |
| `wg0` | 8 Tunnel to anything else | 43 |
| `vtnet1_vlan30` | LAB 4 Nothing else on the gateway | 2 |
| `vtnet1_vlan30` | LAB 7 Lab to other private networks | 10 |

The tunnel's IPv6 rule logged nothing: WireGuard drops IPv6 from these peers before pf sees it,
as it does the spoofed source of A6.

## Repeat it

Start VMs 209 and 208 and their listeners as on day 9. For the student side, create a test client
in a namespace (`ip link add wg-student type wireguard`, key from `wg genkey` through stdin, peer
with `allowed-ips 0.0.0.0/0`, then `ip link set wg-student netns student`) and put its public key
on the `student` peer with `wireguard.php`. Delete the namespace afterwards. For the admin side,
use `wg-adlab` with `admin-path.php on`, and finish with `admin-path.php off`.
