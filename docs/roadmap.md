# Roadmap

Delivery is incremental: each step validates an architectural assumption **before** the
catalog grows. The first goal is not 32 environments; it is proving that one simple
environment can be **created, validated, used and removed safely**. New families then reuse
modules that are already tested.

| Milestone | Delivery and exit condition | Status |
|---|---|---|
| **M0 — Foundation** | Schemas, `adlab init/doctor/plan`, pilot lab, version matrix | 🟡 in progress |
| **M1 — MVP** | Standalone Proxmox, OPNsense + WireGuard; **AD-01** and **AD-03** with approved deploy/reset/destroy and gates G2a–f | ⬜ |
| **M2 — Services** | AD-06, AD-09, AD-14; reusable identity, file and application roles | ⬜ |
| **M3 — Advanced identity** | AD-17, AD-24: PKI/AD CS and multiple domains; inter-site tests | ⬜ |
| **M4 — Observability** | AD-30: logs, evaluation and defensive replay (Purple Team) | ⬜ |
| **M5 — Catalog** | The remaining 24 families, released in batches after human pilots | ⬜ |
| **M6 — Optimization** | Blue-green, scheduler, quotas, coordinated snapshots, metrics | ⬜ |

## Portability (in parallel with the catalog)

| Milestone | Delivery |
|---|---|
| M1 (MVP) | Standalone Proxmox, OPNsense, WireGuard; install/reset/destroy approved |
| M2 | A single multi-node cluster and multiple clusters; placement, inter-site routes |
| M3 | AWS EC2 backend: private VPC, images, IAM, cost and TTL controls, two pilot scenarios |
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
engagement format. Dates are in the daily plan (`docs/planning/`).

## Decisions to record

Every architectural decision gets a short [ADR](./adr/): provider, state strategy, network
between clusters, template conventions, secrets model, student access, reset strategy and
acceptance criteria. A decision can be revisited when capacity measurements or compatibility
problems call for it, without retroactively changing what earlier versions meant.
