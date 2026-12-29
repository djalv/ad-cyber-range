# OPNsense reference policy

## Target (ACTIVE state)

| Source → destination | Policy |
|---|---|
| Student VPN → run networks | Allow only the CIDRs and services in the run's scope |
| Run → student VPN / personal LAN | Deny new connections; allow only stateful return traffic |
| Run → Internet / other runs / management | **Deny** by default, IPv6 included |
| Run → internal DNS/NTP | Allow only the approved resolvers and time sources |
| Control plane → run | Deny, or limit to the flows strictly needed after bootstrap |
| Run → external collector | Authenticated ingestion only; no reverse console |

**Kill switch:** losing the controller or the tunnel keeps everything blocked. Reopening access
requires passing gate G2 again. See [`docs/acceptance-gates.md`](../../docs/acceptance-gates.md).

## As implemented (plan days 9 and 10)

The lab's rules came on day 9, the tunnel's on day 10; the external collector is not built yet.
[`gateway_policy.py`](../../src/adlab/engine/gateway_policy.py) is the source of truth for everything
below, and [`adlab gateway`](./README.md#the-policy-and-the-tunnel-day-52) applies it. Evidence: [G2, day 9](../../docs/acceptance/2026-11-28-g2-day09-default-deny.md) and
[N-01, day 10](../../docs/acceptance/2026-11-28-n01-day10-wireguard.md).

### Aliases

| Alias | Type | Content |
|---|---|---|
| `LAB_NETS` | network | 10.29.10.0/24, 10.29.20.0/24, 10.29.30.0/24: the lab segments with an interface on the gateway ([ADR-0020](../../docs/adr/0020-lab-addressing-plan.md)) |
| `LAB_GATEWAYS` | host | 10.29.10.1, 10.29.20.1, 10.29.30.1: the gateway on each lab VLAN |
| `MGMT_NETS` | network | The network around the lab (192.168.1.0/24) and every machine of `network.protected` in the installation file |
| `RFC1918` | network | 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16 |
| `VPN_NET` | network | 10.220.0.0/24: the WireGuard tunnel |
| `VPN_STUDENTS` | host | 10.220.0.10: the student peer |
| `ADMIN_OPEN` | external | Empty, or 10.220.0.2 while the engine configures a run: ADMIN_PATH |
| `RUN_ALLOWED` | external | Empty, or the segments of the run that is open to its student |
| `ADMIN_PORTS` | port | 22, 5985, 5986: SSH and WinRM |

A protected machine inside the home LAN adds nothing to `MGMT_NETS`. One outside it does, so the alias
stays right if management ever leaves the home LAN.

Each alias, rule and VLAN, and the group, ends its description with `[adlab:<installation id>]`: the mark of
what `adlab gateway` may change.

### Rules on the `LAB` group

The interface group `LAB` holds LAB_CLIENT, LAB_SERVER and LAB_IDENTITY (VLANs 10, 20, 30); a new
lab VLAN joins the group and inherits the policy. Every rule is inbound and quick (first match
wins), in this order:

| # | Action | Protocol | Source → destination | Log | Why |
|---|---|---|---|---|---|
| 1 | block | IPv6, any | any → any | yes | The lab is IPv4-only |
| 2 | pass | ICMP echo | `LAB_NETS` → `LAB_GATEWAYS` | | Diagnostics: the gateway answers ping |
| 3 | pass | UDP 123 | `LAB_NETS` → `LAB_GATEWAYS` | | Domain controllers sync time from the gateway |
| 4 | block | any | any → the firewall itself | yes | No web UI, SSH or DNS from the lab (G2d) |
| 5 | pass | any | `LAB_NETS` → `LAB_NETS` | | Traffic inside the run, across its VLANs |
| 6 | block | any | any → `MGMT_NETS` | yes | Lab → home LAN, Proxmox, controller, gateway WAN |
| 7 | block | any | any → `RFC1918` | yes | Lab → any other private network (the tunnel included) |
| 8 | block | any | any → any | yes | Lab → the Internet |

`LAB_NETS` must list only segments the gateway serves. Until 2026-12-27 it was the whole
10.29.0.0/16: rule 5 then passed a packet for, say, 10.29.40.5, which has no route here but the
default one, and it left through the WAN towards the home router. Rule 7 now drops it. A new VLAN is
added to this alias on the day its interface is created.

Rule 4 must precede rule 5: the gateway's lab addresses are inside `LAB_NETS`, so the "inside
the run" rule would otherwise open every service of the gateway to the lab. Rules 6 and 7 block
what rule 8 would block anyway; they exist so that the log says *which* boundary a packet tried
to cross.

Nothing passes from the WAN into the lab: the WAN has only the two management rules of day 8
(443 and 22 to the firewall itself) and WireGuard's UDP 51820 (day 10), and everything else meets
OPNsense's default deny. The lab cannot open connections into the tunnel either: 10.220.0.0/24 is
private, so rule 7 drops them, while the replies to connections the peers opened pass as state.

### The tunnel

Rules on the `wireguard` group (every WireGuard instance), inbound and quick, in this order. The
source of a packet is trustworthy here: WireGuard drops any packet whose source is not in its
peer's allowed IPs, so 10.220.0.2 is always the controller.

| # | Action | Protocol | Source → destination | Log | Why |
|---|---|---|---|---|---|
| 1 | block | IPv6, any | any → any | yes | The tunnel is IPv4-only |
| 2 | block | any | any → the firewall itself | yes | No web UI, SSH or DNS from a peer (G2d) |
| 3 | pass | TCP `ADMIN_PORTS` | `ADMIN_OPEN` → `LAB_NETS` | | **ADMIN_PATH**: SSH and WinRM for configuring a run |
| 4 | pass | ICMP echo | `ADMIN_OPEN` → `LAB_NETS` | | ADMIN_PATH: ping |
| 5 | block | any | `VPN_STUDENTS` → anything but `LAB_NETS` | yes | The ceiling: no content of `RUN_ALLOWED` leads out of the lab |
| 6 | pass | any | `VPN_STUDENTS` → `RUN_ALLOWED` | | The student works on the run's segments |
| 7 | block | any | any → `VPN_NET` | yes | No peer reaches another |
| 8 | block | any | any → `MGMT_NETS` | yes | No peer reaches management through the tunnel |
| 9 | block | any | any → any | yes | Everything else: other segments, the Internet |

The engine fills and empties `ADMIN_OPEN` and `RUN_ALLOWED` through the API
([ADR-0029](../../docs/adr/0029-the-engine-opens-access-through-two-tables.md)). They live in pf's
memory only: a restart of the gateway, and every change by `adlab gateway`, close both ways. pf keeps an
open connection alive after its rule stops matching, so whoever closes a way also cuts its
connections. [`admin-path.php`](./admin-path.php) `on|off|status` does it by hand for ADMIN_PATH.

On the WAN: pass UDP 51820 from the WAN subnet to the WAN address, `reply-to` disabled, like the
management rules (the peers share the WAN subnet).

### Around the rules

- **Outbound NAT is manual with no rules.** A lab packet that a broken rule let through would
  still leave with its 10.29.x source, which the home router does not route back.
- **The installer's "allow LAN to any" rules** (IPv4 and IPv6, legacy rules on LAB_CLIENT) are
  removed.
- **No DNS or DHCP on the gateway.** Unbound and dnsmasq are disabled: the lab resolves through
  its domain controllers and uses static addresses. The gateway itself resolves through the
  home router.
- **NTP**: `ntpd` syncs from the OPNsense pool over the WAN and answers on the lab gateways
  (rule 3). It listens on every interface; the WAN has no rule for port 123.
- **IPv6** stays disabled on every interface (*Allow IPv6* off, interfaces `IFDISABLED`), so the
  kernel drops IPv6 before the filter; rule 1 is the second layer, which is why its counter
  stays at zero.
- The policy keeps no state on the controller: stopping `adlab-ctl` changes nothing here, and its
  tunnel reaches nothing while ADMIN_PATH is off (G2e).
- **No outbound NAT for the tunnel either**: 10.220.0.x never leaves the gateway translated.

### Check it

`adlab gateway --plan` compares all of this with the gateway, and answers `nothing to change`. To look for
yourself, on the gateway (`ssh adlab-opn "sh -s"`):

```sh
pfctl -sr | grep ' on LAB '          # the eight rules, in order
pfctl -sr | grep ' on wireguard '    # the nine rules, in order
pfctl -sn | grep -c '^nat '          # 0: no outbound NAT
ifconfig -g LAB                      # vtnet1_vlan10, vtnet1_vlan20, vtnet1_vlan30
sockstat -4l | grep -E ':53 |:67 '   # nothing
pfctl -t LAB_NETS -T show            # and the other aliases
php admin-path.php status            # off, unless a run is being configured
```

Then the probe tests of the [G2](../../docs/acceptance/2026-11-28-g2-day09-default-deny.md) and
[N-01](../../docs/acceptance/2026-11-28-n01-day10-wireguard.md) evidence.
