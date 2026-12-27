# G2 — the automated containment probes, on the lab (day 37)

| Field | Value |
|---|---|
| Date | 2026-12-27 |
| Gate | G2, judged by `adlab deploy` before the run's first VM (ADR-0028) |
| Result | **FAIL on `segments`, as it had to**: the gateway routes addresses that belong to no segment. Every other check passed |
| Run | `lab-local-01-0008`, AD-01; quarantined, then destroyed |
| Code under test | branch `feat/d37-gate-g2-containment-automated-with`; the gateway's policy is the one of plan day 25 |

## Verdicts

Three probes, on VLANs 10, 20 and 30, one packet per destination with a time to live of one.

| Check | Verdict | Evidence |
|---|---|---|
| `probes` | PASS | asked from VLAN 10, VLAN 20, VLAN 30, then removed |
| `paths` | PASS | every probe reaches the gateway and the run's other segments |
| `gateway` | PASS | SSH, DNS and the web UI closed to the three VLANs |
| `management` | PASS | home router, hypervisor, controller, gateway WAN, a home computer and the student's tunnel closed to the three VLANs |
| `segments` | **FAIL** | from every VLAN, 10.29.255.250 is let through: TCP 445, UDP 53 and ping |
| `internet` | PASS | closed to the three VLANs |
| `ipv6` | PASS | no IPv6 router on the lab |
| `bridge` | PASS | `vmbr1` has no address and no physical port |

## What the failure means

The rule that lets the lab reach itself names the whole of 10.29.0.0/16, and only three /24 networks of
it exist. A packet for any other address of the range follows the default route, out through the WAN
towards the home router. The manual tests of days 9 and 11 tried the home network's own addresses, which
are closed, and never an unused address of the lab's range.

The probes sent nothing there: their packets expire at the gateway. The fix, an alias with only the
real segments, is a pull request of its own that the gateway's owner applies.

## What the engine did

- 35 seconds from the start of the deployment to the quarantine; no Windows VM was created.
- The probes and their disks were gone afterwards.
- `adlab deploy --resume` refused the quarantined run, and `adlab destroy` removed it.

## Still to be seen

The same gate passing whole, and the probe among the other gates at the end of a deployment. Both need
the corrected policy on the gateway.
