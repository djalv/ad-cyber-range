# Roadmap

Delivery is incremental: each step validates an architectural assumption **before** the
catalog grows. The first goal is not 42 environments; it is proving that one simple
environment can be **created, validated, used and removed safely**. New families then reuse
modules that are already tested.

| Milestone | Delivery and exit condition | Status |
|---|---|---|
| **M0 — Foundation** | Schemas, `adlab init/doctor/plan`, pilot lab, version matrix | ✅ closed 2026-11-29 ([exit check](#m0-exit-check-2026-11-29)) |
| **M1 — MVP** | Standalone Proxmox, OPNsense + WireGuard; **AD-01** and **AD-03** with approved deploy/reset/destroy and gates G2a–f | 🔄 built; [what the acceptance still needs](./acceptance/M1.md) |
| **M2 — Services** | AD-06, AD-09, AD-14; reusable identity, file and application roles | ⬜ |
| **M3 — Advanced identity** | AD-17, AD-24: PKI/AD CS and multiple domains; inter-site tests | ⬜ |
| **M3-C — CRTE track** | AD-33 to AD-42 and new variants of AD-07, AD-08, AD-13 and AD-17; the controlled egress with gate G2g; every learning objective practised ([crte-track.md](./crte-track.md)) | ⬜ |
| **M4 — Observability** | AD-30: logs, evaluation and defensive replay (Purple Team) | ⬜ |
| **M5 — Catalog** | The remaining 24 families, released in batches after human pilots | ⬜ |
| **M6 — Optimization** | Blue-green, scheduler, quotas, coordinated snapshots, metrics | ⬜ |

The [daily plan](./planning/) covers all of it, task by task and in the order of the work; its
"Spec coverage" sheet lists every section, gate, criterion, command and family of the specification
with the tasks that deliver it. Two orders of the specification are kept: the engagement mode and
the AI reviewer come before the catalog grows, and each family's study text comes before its lab.

## M0 exit check (2026-11-29)

Against the specification (chapter 10: inventory, network plan, restricted API account, state,
isolation ADR) and the row above. The work is plan days 1–16.

| Deliverable | Where | Status |
|---|---|---|
| Host inventory and the Basic profile | `scripts/host-inventory.sh`, ADR-0019 | Done |
| Network plan | `docs/network-plan.md`, ADR-0020 | Done |
| Restricted API account | `docs/guides/proxmox-automation-account.md` (tokens with least privilege, 13 API tests) | Done |
| State | The controller's age-encrypted secret store and backups (`docs/guides/backups.md`) | Done for secrets; per-run Terraform state comes on day 19 (M1) |
| Isolation ADRs and evidence | ADRs 0007, 0008, 0011, 0012, 0023; G2 and N-01 records in `docs/acceptance/` | Done |
| Schemas | `schemas/`, `adlab validate` | Done |
| `adlab init/doctor/plan` | The CLI | Interface only at M0; `plan` came on day 33, `init` and the platform's checks on day 47 (M1) |
| Pilot lab | Gateway, tunnel and three image templates (`packer/BUILDS.md`) | The infrastructure is done; the AD-01 pilot run is day 27 (M1) |
| Version matrix | `docs/support-matrix.md`, image templates included | Done |

Day 12, the student station (a Kali VM on the Windows PC), moved to M1: it needed the maintainer at
that PC, and the station is first needed for the day 28 training session.

## Portability (in parallel with the catalog)

| Milestone | Delivery |
|---|---|
| M1 (MVP) | Standalone Proxmox, OPNsense, WireGuard; install/reset/destroy approved |
| M2 | A single multi-node cluster and multiple clusters; placement, inter-site routes. First step: a second Proxmox node for capacity ([ADR-0024](./adr/0024-second-node-capacity-cluster.md), plan days 87–92), then a third ([ADR-0040](./adr/0040-a-third-node.md), days 370–372) |
| M3 | AWS EC2 backend: private VPC, images, IAM, cost and TTL controls, two pilot scenarios. It takes only what does not fit at home, on Spot instances and within US$ 20 a month ([ADR-0037](./adr/0037-home-first-and-a-cheap-cloud.md)). It waits for the capacity decision at the end of the Intermediate level, and for the maintainer to open the account |
| M4 | Tailscale, then Headscale; compatibility, revocation, isolation and failure tested |

## AI integration (optional, after M1)

| Increment | Delivery |
|---|---|
| M1-A | **Read-only** local MCP server (diagnostics and planning) |
| M1-B | Operation requests that need explicit **local approval** |
| Later | Remote plugin, subject to a security review; never a condition for the self-hosted release |

## Engagements and evaluation (after M1)

| Increment | Delivery |
|---|---|
| M1-C | Engagement mode (ADR-0021): a contract per run, `adlab finish`, a verified report (`facts.json`), `adlab retest`, background activity |
| M1-D | Post-engagement AI reviewer (ADR-0022): `adlab review`, anchored rubric, calibration, simulated debrief |

Neither is required for v0.1.0, but every Fundamental training run after them uses the
engagement format, after its study text ([`docs/learn/`](./learn/), written before its lab). Dates are in
the daily plan (`docs/planning/`).

## Decisions to record

Every architectural decision gets a short [ADR](./adr/): provider, state strategy, network
between clusters, template conventions, secrets model, student access, reset strategy and
acceptance criteria. A decision can be revisited when capacity measurements or compatibility
problems call for it, without retroactively changing what earlier versions meant.
