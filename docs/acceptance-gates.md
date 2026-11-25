# Acceptance gates

A scenario whose VMs **boot** but whose DNS, domain join or application dependencies are broken
is not ready for training. Likewise, a scenario that works but has an unauthorized route to a
real network stays **blocked**. The gates run before student access opens and produce a
machine-readable result.

## Infrastructure and curriculum gates

| Gate | Pass criteria |
|---|---|
| **G0 — Contract** | Valid schema, pinned versions, dependencies satisfied, capacity reserved |
| **G1 — Infrastructure** | Expected VMs and disks exist; networks are correct; nothing outside the run |
| **G2 — Containment** | Positive tests of the allowed paths and **negative** tests of every boundary pass; no stray routes |
| **G3 — Identity** | DNS, time sync, domain controller health, domain membership and the expected synthetic identities |
| **G4 — Services** | Applications and their dependencies work; authorized users can use the test resources |
| **G5 — Curriculum** | The family's invariants hold; the briefing is sanitized and the rubric defined |
| **G6 — Lifecycle** | Reset and destroy proven; no leftovers; reservations released |

## Additional release gates (containment)

| Gate | Required outcome |
|---|---|
| **G2a — Routes** | No overlapping CIDRs; no path from the run to the LAN, management or the Internet |
| **G2b — VPN** | An authorized student reaches only their own run; a revoked identity cannot connect |
| **G2c — Egress** | Attempts to controlled test destinations outside the scope are blocked, IPv4 **and** IPv6 |
| **G2d — Edge** | No gateway, hypervisor or cloud API administration is reachable by the student |
| **G2e — Failure** | Losing the controller or the tunnel keeps traffic blocked; the **kill switch** works |
| **G2f — Cleanup** | Routes, rules, keys, disks and ephemeral resources are reconciled after destroy |

## Principles

- A successful `ping` or a single open port proves nothing about isolation. Negative tests use
  **destinations you control**, never scans of third-party networks.
- `UNKNOWN` on a mandatory security check blocks release exactly like `FAIL`.
- Any containment failure moves the run to **QUARANTINED**; reopening it requires passing G2
  again.
- The hardened variant of a scenario needs **positive** tests for legitimate access and
  **negative** tests for the exposure it is meant to fix.

## Additional acceptance criteria (installation, network, AI)

Installation tests (`I-01…I-04`), network and VPN tests (`N-01…N-05`), engagement tests
(`EG-01…EG-06`), AI integration tests (`AI-01…AI-08`) and AI reviewer tests (`RV-01…RV-06`)
complement the gates above. Examples:

- **I-01** Install on a clean, supported environment → an explicit plan; no vulnerable VM is
  reachable before the gates pass.
- **N-02** Revoke a peer with an active connection → new flows are blocked; existing state is
  torn down and verified.
- **AI-04** Inject malicious instructions into messages or logs → no unregistered action runs.
- **AI-08** Trigger an isolation failure or exceed a cost limit → the engine blocks the
  operation whatever the AI recommends.

On every change, CI runs schema validation, unit tests, infrastructure-code linting and
dependency checks. Proxmox integration needs a **segregated** runner and dedicated test
resources, and **never** runs automatically against production hosts.
