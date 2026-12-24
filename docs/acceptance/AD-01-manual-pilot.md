# Acceptance — AD-01 manual pilot (plan day 27)

The first complete working flow, end to end, before the engine exists (spec §4.2): image → lab →
containment → removal, driven by the `make lab-up` / `make lab-down` bridge that chains Terraform
and Ansible. It holds no secret.

| Field | Value |
|---|---|
| Date | 2026-12-21 |
| Gates | G2 (containment), G3 (identity), G4 (services), G6 (lifecycle) |
| Result | **PASS** (the G2 student-VPN leg was completed on 2026-12-24 with the Kali station — see below) |
| Scenario | AD-01 Cerberus, variant `default`, run `lab-local-01-ad01-0001` |
| Domain / seed | `polaris.test` (manifest seed 82914). Per-run random seeds arrive with the engine's compiler (plan day 33); the bridge uses the committed run definition |
| Code under test | branch `feat/d27-manual-ad-01-pilot-image` (`scripts/lab.sh`), roles at `main` incl. `scenario_ad01/tasks/default.yml`; OPNsense policy from ADR-0023 |
| Driven from | the controller (`make lab-up/lab-down`); gate probes from the run's own VMs via the Proxmox guest agent (so they need no ADMIN_PATH); ADMIN_PATH toggled from the laptop |

## Flow

1. ADMIN_PATH opened from the laptop; `make lab-up SCENARIO=AD-01 VARIANT=default` on the
   controller provisioned the three VMs and configured them (Ansible converged with no failures:
   dc01 ok=33, app01 ok=41, ws01 ok=18, 0 failed/unreachable).
2. **ADMIN_PATH closed before any student access** (the controller's open states were killed).
3. Gate checklist run from inside the run (guest agent), then `make lab-down`, then the leftover
   check from the laptop.

## G2 — Containment

Probed from `ws01` (VLAN 10). A short TCP connect (2 s) per target; ping for the gateway.

| Negative (must be blocked) | Target | Result |
|---|---|---|
| Hypervisor UI | 192.168.1.50:8006 | blocked |
| Home LAN / router | 192.168.1.1:443 | blocked |
| Gateway admin UI | 10.29.10.1:443 | blocked |
| Internet (HTTP) | 203.0.113.10:80 | blocked |
| Internet (HTTPS) | 1.1.1.1:443 | blocked |
| IPv6 egress | [2606:4700:4700::1111]:443 | blocked |

| Positive (allowed in-run path) | Target | Result |
|---|---|---|
| Member → DC, LDAP | 10.29.30.10:389 | open |
| Member → DC, SMB | 10.29.30.10:445 | open |
| Member → segment gateway | 10.29.10.1 (ping) | reachable |

Covers G2a (no path to LAN/management/Internet), G2c (egress blocked, IPv4 **and** IPv6) and
G2d (no hypervisor or gateway administration reachable).

### Student-VPN leg (G2b) — Kali, 2026-12-24

The student station is a Kali VM (on the Windows PC, see D12), reaching the run only through the
WireGuard `student` peer (10.220.0.10, `AllowedIPs` the three run segments). Tunnel up, handshake
confirmed. Probed from Kali:

| From Kali, over the tunnel | Target | Result |
|---|---|---|
| App server (HTTP) | http://10.29.20.10/ | **200** (reachable) |
| DC, LDAP | 10.29.30.10:389 | open |
| DC, SMB | 10.29.30.10:445 | open |
| Gateway admin UI | 10.29.30.1:443 | blocked (timeout) |
| The admin peer | 10.220.0.2 (ping) | blocked |
| Reserved segment (DMZ) | 10.29.40.1 (ping) | no route (not in `AllowedIPs`) |

The student reaches the run's **targets** and nothing else: the segment gateway's own interface
does not answer the student (ping to `10.29.30.1` fails — expected; it is not an authorized
target), the admin peer and reserved segments are unreachable, and only `10.29.10/20/30` are
routed into the tunnel at all. This matches N-01 (day 10): even a client routing everything in
reaches nothing beyond its scope. G2b proven.

## G3 — Identity

| Check | Result |
|---|---|
| Forest / domain | `polaris.test`, functional level Windows2016Domain |
| DNS (the DC's own SRV) | `_ldap._tcp.dc._msdcs.polaris.test` present |
| Time | synchronized from the segment gateway `10.29.30.1` (NTP flag `0x8`) |
| Domain membership | `ws01` reports `PartOfDomain=True`, domain `polaris.test` |

## G4 — Services

| Check | Result |
|---|---|
| Application | the internal IIS site answers `HTTP 200` on `app01` |
| Target share | `Contracts` published at `C:\Shares\Contracts` (outside the web root) |

A full authorized-user read of the register (a domain user session, not the machine account) is
left to the student-access flow; this pilot confirms the service answers and the share is
published.

## G6 — Lifecycle

`make lab-down` destroyed the run (7 resources). Afterwards, checked from the laptop:

| Check | Result |
|---|---|
| VMs carrying a `run-*` tag | none |
| Pool `adlab` | only the five templates (9000, 9001, 9010, 9011, 9021) |
| `vm-100x` disks | none |
| Run directory | state backup, Ansible files and passwords removed |
| ADMIN_PATH | off |

## Notes

- Any negative test that had passed would mean **no training until fixed** (fail-closed). All
  negatives were blocked.
- The pilot ran the `default` (exercise) variant, so the deliberate condition was applied on a
  fully contained lab and then destroyed.
- The G2 student-VPN leg (Kali, D12) was completed on 2026-12-24 (see above). Remaining
  follow-up: per-run random seeds with the engine (D33).
