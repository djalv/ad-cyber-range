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

## As implemented (plan day 9)

The lab half of that policy, without the VPN rows: WireGuard arrives on day 10 and the student
rules with it. [`policy.php`](./policy.php) applies everything below and is the source of truth;
run it again after editing it. First evidence: [G2, day 9](../../docs/acceptance/2026-11-28-g2-day09-default-deny.md).

### Aliases

| Alias | Type | Content |
|---|---|---|
| `LAB_NETS` | network | 10.29.0.0/16: every lab segment ([ADR-0020](../../docs/adr/0020-lab-addressing-plan.md)) |
| `LAB_GATEWAYS` | host | 10.29.10.1, 10.29.20.1, 10.29.30.1: the gateway on each lab VLAN |
| `MGMT_NETS` | network | 192.168.1.0/24 (home LAN), .50 (Proxmox), .240 (controller), .241 (gateway WAN) |
| `ADMIN_CONTROLLER` | host | 192.168.1.240, for the control-plane rules of later days |
| `RFC1918` | network | 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16 |

`MGMT_NETS` names the hosts although the home LAN contains them, so the alias stays right if
management ever leaves the home LAN.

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

Rule 4 must precede rule 5: the gateway's lab addresses are inside `LAB_NETS`, so the "inside
the run" rule would otherwise open every service of the gateway to the lab. Rules 6 and 7 block
what rule 8 would block anyway; they exist so that the log says *which* boundary a packet tried
to cross.

Nothing passes from the WAN into the lab: the WAN has only the two management rules of day 8
(443 and 22 to the firewall itself), and everything else meets OPNsense's default deny.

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
- The policy keeps no state on the controller: stopping `adlab-ctl` changes nothing here (G2e).

### Check it

On the gateway (`ssh adlab-opn "sh -s"`):

```sh
pfctl -sr | grep ' on LAB '          # the eight rules, in order
pfctl -sn | grep -c '^nat '          # 0: no outbound NAT
ifconfig -g LAB                      # vtnet1_vlan10, vtnet1_vlan20, vtnet1_vlan30
sockstat -4l | grep -E ':53 |:67 '   # nothing
pfctl -t LAB_NETS -T show            # and the other aliases
```

Then the probe tests of the [G2 evidence](../../docs/acceptance/2026-11-28-g2-day09-default-deny.md).
