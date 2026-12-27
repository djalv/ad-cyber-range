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

### What `adlab deploy` judges today

G0, G1 and G3 (plan day 36) and G2 (plan day 37, [ADR-0028](./adr/0028-containment-probes-expire-at-the-gateway.md)).
The rules are in `src/adlab/validation/`; the verdicts, with one line of evidence each, go to `gates.json` in the run's directory and to `adlab status`. In the blind
and exam modes only the verdicts are shown, since the evidence names the run's machines.

| Gate | Check | Passes when |
|---|---|---|
| G0 | `schema` | the scenario's files satisfy their schemas and models |
| G0 | `versions` | the Terraform providers and Ansible collections in use are the pinned ones |
| G0 | `capacity` | the run's RAM fits each node |
| G1 | `vms` | every VM exists and runs, and nothing else carries the run's tag |
| G1 | `hardware` | cores and memory are the defined ones, and the system disk is at least as large |
| G1 | `networks` | each VM has one NIC, on `vmbr1`, in its segment's VLAN |
| G2 | `probes` | every probe was created, asked and removed, and the hypervisor's bridge was read |
| G2 | `paths` | the probe reaches the gateway by ping and the run's other segments |
| G2 | `gateway` | SSH, DNS and the web UI of the gateway do not answer on any lab address |
| G2 | `management` | nothing in the installation file's `network.protected` can be reached |
| G2 | `segments` | an address of the lab's range that belongs to no segment is not routed |
| G2 | `internet` | TCP, UDP and ping to the Internet are dropped |
| G2 | `ipv6` | no IPv6 router answers or announces itself |
| G2 | `bridge` | `vmbr1` has no address of the hypervisor and no network card |
| G3 | `dns` | on every host the domain resolves to its controllers, and their SRV record exists |
| G3 | `time` | every clock is within 60 s of the gateway's |
| G3 | `directory` | no dcdiag test failed, event-log tests aside |
| G3 | `membership` | every other host belongs to the domain and its secure channel works |
| G3 | `identities` | every user of the manifest exists |

G2 also runs before the first VM is created, from every segment of the run. An open way there or later
quarantines the run: its VMs are powered off and it can only be destroyed.

A fact that could not be collected is `UNKNOWN`. A run blocked for any other reason becomes FAILED;
after the cause is fixed, `adlab deploy --resume RUN_ID` judges every gate again. The run stays in
VALIDATING, closed, until G4 and G5 exist.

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
- Any containment failure moves the run to **QUARANTINED**: it is powered off, and another one has to
  pass G2 from the start.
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
