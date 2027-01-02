# AD Cyber Range

> An **identity and Active Directory security** training platform built on **disposable**
> instances. Every exercise is provisioned, validated, used and destroyed, then rebuilt from
> trusted images rather than from machines that were just compromised.

[![CI](https://github.com/djalv/ad-cyber-range/actions/workflows/ci.yml/badge.svg)](https://github.com/djalv/ad-cyber-range/actions/workflows/ci.yml)
[![IaC Validate](https://github.com/djalv/ad-cyber-range/actions/workflows/iac-validate.yml/badge.svg)](https://github.com/djalv/ad-cyber-range/actions/workflows/iac-validate.yml)
[![Schema](https://github.com/djalv/ad-cyber-range/actions/workflows/schema-validate.yml/badge.svg)](https://github.com/djalv/ad-cyber-range/actions/workflows/schema-validate.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](./LICENSE)
[![Status: M1 in progress](https://img.shields.io/badge/status-M1%20in%20progress-orange.svg)](./docs/roadmap.md)

---

## ⚠️ Responsible use

This project builds **deliberately vulnerable environments** under controlled conditions. It
exists for **authorized study, training and defense** on infrastructure you own or are
explicitly allowed to use, **isolated from production systems**. It is neither an exploitation
manual nor a product ready for multi-tenant use on the Internet.

- Every account, dataset and organization in the scenarios is **fictitious**.
- No vulnerable VM may have a public IP or a route to real networks. Isolation is an
  acceptance requirement, not a recommendation (see [SECURITY.md](./SECURITY.md) and the
  [containment gates](./docs/acceptance-gates.md)).
- Read the [security policy](./SECURITY.md) **before** provisioning anything.

---

## Why it exists

A conventional AD lab is built once, so the person who built it already knows the topology
before training starts, and every change made during an exercise stays on the machines. Here,
**each exercise is a disposable instance**: the permanent infrastructure holds only what
provisioning needs, while the domain, servers and fictitious data belong to the instance and
are removed when it ends.

The catalog has **42 scenario families**: four levels (Fundamental, Intermediate, Advanced,
Specialist) and a [CRTE track](./docs/crte-track.md). A family defines the skills and the
invariants; each concrete instance gets its own names, addresses and objects from a reproducible `seed`.
**Domain Admin is not the universal goal.** Each briefing asks for something narrower: prove a
limited exposure, find a misplaced trust boundary or show that a countermeasure works.

## Architecture at a glance

```
┌─────────────────┐     ┌──────────────────────┐     ┌──────────────────────────┐
│ Student /        │     │  VPN + external       │     │  Run networks (exercise)  │
│ training VM      │────▶│  firewall (OPNsense + │────▶│  LAB-CLIENT / LAB-SERVER  │
│ (Kali)           │     │  WireGuard)           │     │  LAB-IDENTITY / LAB-DMZ   │
└─────────────────┘     └──────────────────────┘     │  LAB-TELEMETRY            │
   control plane            mandatory boundary        └──────────────────────────┘
   (Terraform/Ansible        (default-deny, kill         disposable machines
    outside the targets)      switch, no egress)
```

Three planes, each with its own rules and identities:

| Plane | Contents | Owned by |
|---|---|---|
| **Control** | Scenario engine (`adlab`), state, run inventory | Maintainer |
| **Virtualization** | Proxmox hosts or the AWS EC2 backend, storage, bridges | Maintainer |
| **Exercise** | **Disposable** domains, servers and networks | Generated per instance |

Details in [`docs/architecture.md`](./docs/architecture.md).

## Stack

| Layer | Technology | Role |
|---|---|---|
| Images | **Packer** | Versioned Windows Server, Windows client and Linux templates |
| Provisioning | **Terraform** (`bpg/proxmox` provider, AWS) | Creates and removes the declared VMs, disks and networks |
| Configuration | **Ansible** (`microsoft.ad`, `ansible.windows`) | AD DS, DNS, domain members, synthetic data |
| Orchestration | **`adlab`**, a Python CLI/TUI (Typer, Textual, Pydantic, Jinja2, Ansible Runner) | Compiles manifests, reserves capacity, drives the phases |
| Access | **WireGuard** + **OPNsense** (Tailscale/Headscale later) | Authenticated channel plus containment boundary |
| Backend | **Proxmox VE** (single host, cluster, multi-cluster) or **AWS EC2** | Runs the machines |
| Assistant (optional) | **Local MCP** server (P1) | AI-assisted diagnostics and planning; never acts on its own |

## Run lifecycle

```
PLANNED → PROVISIONING → CONFIGURING → VALIDATING → READY/ACTIVE → FINISHED (→ REMEDIATING) → DESTROYING/DESTROYED
                                                          └── FAILED / QUARANTINED (access blocked)
```

Student access opens only **after** every [gate](./docs/acceptance-gates.md) (G0–G6 and
G2a–G2f) passes. Any containment failure quarantines the run.

## The `adlab` interface

> The [roadmap](./docs/roadmap.md) shows how far each milestone is.

```bash
adlab wizard                       # describe, plan and approve an installation, step by step
adlab init                         # only describe it, by questions or --config FILE
adlab install                      # prepare the host and build the images, from an approved plan
adlab gateway                      # the same for the containment policy and the tunnel
adlab upgrade                      # bring an installation to the version of the code
adlab uninstall                    # remove what the installer made from the host
adlab images  list                 # the Windows images, and when their evaluation ends
adlab doctor                       # check the software and the platform, changing nothing
adlab catalog                      # list the 42 families, their status and compatibility
adlab validate                     # validate scenario manifests against the contract
adlab plan    AD-01 --placement single
adlab deploy  AD-01 --mode blind --seed 82914
adlab status                       # state, gates, access and time left, and why a run stopped
adlab runs                         # every run: how long it took and how it ended
adlab logs    <run-id> [phase]     # what each phase said, with the secrets masked
adlab next    --mode blind         # destroy the finished run and deploy an untrained family
adlab vpn export  <run-id> --public-key <key>   # open a run to a student
adlab vpn revoke  <run-id>         # close it and cut open connections
adlab finish  <run-id>             # end the engagement window and revoke access
adlab report  <run-id> report.md   # compare the report with what the lab saw
adlab report  <run-id> --export kept   # copy what the contract lets outlive the run
adlab remediate <run-id> --public-key <key>     # reopen it for 45 minutes, to apply the fix
adlab retest  <run-id>             # is the exposure gone, and does everything still work?
adlab review  <run-id>             # optional: a language model's opinion on the report
adlab debrief <run-id>             # optional: present the report to a model that plays the client
adlab reset   <run-id>             # deploy the same exercise again, as a new run
adlab destroy <run-id>             # destroy only this run and check that nothing is left
```

Exit codes, `--json` and what to do after a failure: [the command line](./docs/guides/command-line.md). An AI client can
ask questions and, if you allow it, for a deployment that you approve: [the assistant](./docs/guides/assistant.md).

## Quick start

**To train**, you need a Proxmox host. [Getting started](./docs/guides/getting-started.md) goes from an empty one to
the first exercise: the controller, the gateway, `adlab wizard`, and then

```bash
adlab doctor                       # ready?
adlab deploy AD-01                 # about 40 minutes, gates G0 to G5 included
```

**To work on the code**, you need neither Proxmox nor Windows:

```bash
make setup          # virtualenv, the CLI in editable mode and pre-commit hooks
make lint           # strict ruff, mypy --strict, architecture contracts, yamllint, ansible-lint
make validate       # validate every manifest and family definition (adlab validate)
make test           # tests with a 90% coverage floor
```

## Repository layout

```
ad-cyber-range/
├── src/adlab/           # Python application (layered; see docs/architecture.md#layers)
│   ├── cli/             #   command-line interface (Typer)
│   ├── service/         #   application service: the use cases every interface calls
│   ├── engine/          #   manifest compilation, placement, run lifecycle
│   ├── validation/      #   manifest validation and containment gates
│   ├── preflight/       #   non-mutating PASS/WARN/FAIL/UNKNOWN checks
│   ├── scoring/         #   evaluation rubric
│   ├── providers/       #   Proxmox and AWS adapters
│   ├── networking/      #   firewall and VPN adapters (OPNsense, WireGuard)
│   ├── telemetry/       #   records and observability
│   ├── assistant/       #   optional MCP adapter (read-only by default)
│   └── models/          #   Pydantic contracts
├── packer/              # base image templates
├── terraform/           # provisioning modules and stacks
├── ansible/             # roles and per-phase playbooks
├── networking/          # reference OPNsense and WireGuard configuration
├── scenarios/           # catalog plus declarative manifests per family
├── schemas/             # JSON Schemas of the contracts (scenario, installation, diagnostic)
├── docs/                # architecture, guides, ADRs, specification, plan, study texts
├── scripts/             # operational scripts (host inventory)
├── tools/               # generators of the plan, its GitHub issues/project, the spec and study PDFs
└── tests/               # unit and integration tests
```

[`docs/architecture.md`](./docs/architecture.md#mapping-to-the-specification) maps this layout
to the conceptual one in the specification (§13.8). Not every directory has to be implemented
up front: the first working flow, from image to VM removal, comes before the full engine.

## Catalog

| Level | Families | Typical topology |
|---|---|---|
| Fundamental | AD-01 … AD-08 | 1 domain; 15–40 identities; 3–4 VMs |
| Intermediate | AD-09 … AD-16 | 1 domain; 40–100 identities; 4–5 VMs |
| Advanced | AD-17 … AD-24 | 1–3 domains; 100–250 identities; 5–7 VMs |
| Specialist | AD-25 … AD-32 | Multiple sites; 200–1,000 identities; 7–12 VMs |
| CRTE track | AD-33 … AD-42 | One technique per lab, 1–3 domains; 2–4 VMs |

Codenames and themes are in [`docs/catalog.md`](./docs/catalog.md); the machine-readable index
is [`scenarios/catalog.yaml`](./scenarios/catalog.yaml).

## Evaluation

There are no flags. Each run delivers a **client contract** and a **public briefing**, while
the **instructor manifest** (this run's secrets and target identifier, the grading criteria)
stays outside the repository. The exercise variants themselves, each family's deliberate weak
configuration, are public in the `ansible/roles/scenario_*` roles (ADR-0025); their per-run
secrets are not. The engagement ends at a time limit or on `adlab finish`; the lab then measures
what it can (evidence identifiers, audit events, out-of-scope attempts, false positives) and an
optional AI reviewer gives advisory feedback. The rubric totals 100 points:

| Dimension | Points |
|---|---|
| Objectives | 30 |
| Reconnaissance | 15 |
| Validation | 15 |
| Documentation | 15 |
| Impact | 10 |
| Operational discipline | 10 |
| Efficiency | 5 |

Running a tool earns nothing by itself; the quality of the reasoning and of the impact
assessment needs human review. Details in [`docs/evaluation.md`](./docs/evaluation.md).

## Roadmap

| Milestone | Delivery |
|---|---|
| **M0 — Foundation** *(done)* | Schemas, `adlab init/doctor/plan`, pilot lab, version matrix |
| **M1 — MVP** *(current)* | Standalone Proxmox, OPNsense + WireGuard, **AD-01** and **AD-03** with approved deploy/reset/destroy |
| M1-C / M1-D | Engagement mode and the post-engagement AI reviewer |
| M2 — Services | AD-06, AD-09, AD-14; reusable identity, file and application roles |
| M3 — Advanced identity | AD-17, AD-24: PKI/AD CS and multiple domains; inter-site tests |
| M3-C — CRTE track | AD-33 to AD-42: several forests, dMSA, application control and Entra ID |
| M4 — Observability | AD-30: logs, evaluation and defensive replay (Purple Team) |
| M5 — Catalog | The remaining 24 families, released in piloted batches |
| M6 — Optimization | Blue-green, scheduler, quotas, coordinated snapshots, metrics |

More in [`docs/roadmap.md`](./docs/roadmap.md); decisions are recorded in
[`docs/adr/`](./docs/adr/) and the day-by-day plan lives in [`docs/planning/`](./docs/planning/).

## Contributing

Small pull requests, an **independent review** (security plus teaching quality) and a green CI.
Start with [CONTRIBUTING.md](./CONTRIBUTING.md) and the
[Code of Conduct](./CODE_OF_CONDUCT.md); propose scenarios with the "Scenario proposal" issue
template. AI assistants and analysis tools: project context and how to classify findings are
in [AGENTS.md](./AGENTS.md); coding rules are in
[`docs/engineering/coding-standards.md`](./docs/engineering/coding-standards.md).

## License and credits

Code and synthetic data are licensed under **[Apache-2.0](./LICENSE)** (see [NOTICE](./NOTICE)).
The project does **not** redistribute proprietary ISOs, Windows images or license keys; the
operator supplies valid media and licenses. GOAD and Ludus inform architectural choices, and
reusing third-party components requires reviewing their licenses.

The platform can support study for **PNPT, CRTP, CRTE and CRTO**, but it contains no private exam
material and is not official coverage of those certifications.

The full technical specification (v1.3; chapter 16 covers the CRTE track, the cloud
and hybrid identity) is in [`docs/spec/`](./docs/spec/); technical references are in
[`docs/references.md`](./docs/references.md).

A textbook-style study text for the first family, *Active Directory Fundamentals* (AD-01
Cerberus), is in [`docs/learn/`](./docs/learn/). It teaches the concepts behind the exercise and
contains no solution to it.
