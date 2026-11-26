# Architecture

The platform is split into three planes, each with its own communication rules and identities.
The split is more than conceptual: credentials, networks and responsibilities all differ.

```
┌──────────────────────────────── Control plane ───────────────────────────────────┐
│  adlab (CLI/TUI) · scenario engine · state · run inventory · scoring               │
│  Runs Terraform/Ansible from a trusted Linux controller, outside the target set     │
└───────────────┬─────────────────────────────────────────────────────┬──────────────┘
                │ administrative API                                    │
┌───────────────▼────────────────── Virtualization plane ──────────────▼──────────────┐
│  Proxmox hosts (single/cluster/multi-cluster)  |  AWS EC2 backend (VPC/EC2/EBS)      │
│  Storage, bridges/VLANs, approved templates, pools and permissions                   │
└───────────────┬──────────────────────────────────────────────────────────────────────┘
                │ run networks (default-deny)
┌───────────────▼────────────────────── Exercise plane ─────────────────────────────────┐
│  DISPOSABLE domains, servers, workstations and networks · fictitious data             │
│  LAB-CLIENT · LAB-SERVER · LAB-IDENTITY · LAB-DMZ · LAB-TELEMETRY                      │
└──────────────────────────────────────────────────────────────────────────────────────┘
          ▲ authenticated student access through VPN + firewall (mandatory boundary)
```

## Components and boundaries

| Component | Responsible for | Not responsible for |
|---|---|---|
| **Proxmox VE** | Running machines, pools, storage, bridges | Any scenario logic |
| **Packer** | Versioned, bootstrap-ready base images | Instance secrets, which never go into an image |
| **Terraform** | Creating and removing the declared VMs, disks and networks | Changes the student makes inside a VM |
| **Ansible** | Converging AD DS, services and synthetic identities | Re-running one-time creation steps blindly |
| **Scenario engine (`adlab`)** | Compiling manifests, reserving capacity, driving phases, recording state | Releasing a run before its gates pass |
| **Git and CI** | Versioning code, schemas, docs and tests | Storing credentials or evidence |

## Layers

The Python code (`src/adlab/`) uses a layered, ports-and-adapters architecture. Dependencies
only point downward, and CI enforces that with
[import-linter](https://import-linter.readthedocs.io/) contracts (`[tool.importlinter]` in
`pyproject.toml`); it is a checked contract, not a convention.

| Layer | Packages | Responsibility |
|---|---|---|
| Interfaces | `cli`, `tui`, `assistant` | Read input, call the service, render the result |
| Application service | `service` | Use cases; composes the domain with adapters; owns repository defaults |
| Adapters | `providers`, `networking`, `discovery`, `telemetry` | Talk to Terraform, Proxmox, OPNsense, the VPN, WinRM |
| Domain | `engine`, `validation`, `preflight`, `scoring` | Rules, lifecycle states, manifest compilation, gates |
| Models | `models` | Data contracts (Pydantic) |
| Shared kernel | `errors`, `settings` | Exceptions and paths; depend on nothing else |

Detailed rules and examples are in
[`docs/engineering/coding-standards.md`](./engineering/coding-standards.md#2-layered-architecture--ci-import-linter--ruff-tid251).

## Addressing plan

| Logical segment | CIDR (VLAN) | Purpose |
|---|---|---|
| LAB-CLIENT | 10.29.10.0/24 (10) | Workstations and authorized initial access |
| LAB-SERVER | 10.29.20.0/24 (20) | Member servers and applications |
| LAB-IDENTITY | 10.29.30.0/24 (30) | AD DS, DNS and identity services |
| LAB-DMZ | 10.29.40.0/24 (40) | Fictitious services exposed to the student |
| LAB-TELEMETRY | 10.29.50.0/24 (50) | Event collection, when the scenario includes it |

[ADR-0020](./adr/0020-lab-addressing-plan.md) fixes these ranges: the third octet is the VLAN,
the WireGuard tunnel is 10.220.0.0/24, and no range may overlap the home LAN, Docker's default
pools (which is why the specification's 172.29.x example was dropped) or a VPN in use. Every
real management network stays **outside** this space.

## Placement modes

| Mode | Use | Admission condition |
|---|---|---|
| Single | MVP, small scenarios | The scenario fits on one host or cluster |
| Distributed | Large or multi-site scenarios | Connectivity validated and aggregate capacity available |
| Blue-green | Prepare B while A is in use | Each side fits its scenario, with isolation between them |
| Multi-run | Several independent exercises | Quotas, isolation between runs, a mandatory pilot |

## Protecting the administrative layer

- Proxmox tokens belong to automation accounts **restricted** to the pools, templates and
  storage they need, and never to the identity students use.
- Terraform state is marked sensitive, protected at rest, access-controlled and **never**
  shipped with a briefing.
- The controller keeps **its own inventory** of instances, keyed by `run_id`. Before
  destroying anything it reconciles that inventory with the provider's real identifiers and
  the ownership tags. Removing VMs by a generic name-prefix search, on a host that also runs
  permanent services, is never acceptable.

## Mapping to the specification

The specification (§13.8) describes a conceptual layout. This repository uses the Python
src-layout for the code and keeps the infrastructure directories at the top level:

| Specification §13.8 | In this repository |
|---|---|
| `installer/`, `engine/`, `validation/`, `scoring/`, `telemetry/`, `assistant/`, `providers/`, `networking/` | `src/adlab/<subpackage>/`, plus `src/adlab/service/` for the application service |
| `packer/`, `terraform/`, `ansible/`, `networking/` (configuration), `scenarios/`, `schemas/`, `docs/`, `tests/` | top-level directories with the same names |

Not every directory has to exist from the first commit: the first working flow, from image to
VM removal, comes before the complete engine.

See also: [acceptance gates](./acceptance-gates.md) · [roadmap](./roadmap.md) ·
[ADRs](./adr/).
