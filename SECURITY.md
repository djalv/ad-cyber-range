# Security Policy

This project builds **deliberately vulnerable environments** for training. Security therefore
has two sides here, and both are requirements: the security of the **code and the control
plane**, and the **isolation** of the exercise environments.

## Isolation principles (acceptance requirements)

A lab is released to a student only after the [containment gates](./docs/acceptance-gates.md)
pass. In particular:

- **No egress by default.** Vulnerable machines get no public IP and no default route to the
  Internet or to real networks. Two planned families need Microsoft's cloud; their single exception,
  one machine to a short list of names, is [ADR-0039](./docs/adr/0039-controlled-egress-tenant-and-sensor.md)
  and does not exist yet.
- **Default-deny policy.** Only the CIDRs and services in the run's scope are allowed.
- **A mandatory boundary.** Students reach the lab through a VPN (WireGuard) and an external
  firewall (OPNsense). The containment gateway is never part of the target set.
- **Kill switch.** If the controller, the VPN or the gateway fails, traffic stays blocked;
  a failure never grants implicit access. The [emergency runbook](./docs/runbooks/emergency.md)
  closes the lab by hand, without `adlab`.
- **Separate planes.** Proxmox tokens, Terraform state and credentials stay **outside** the
  vulnerable networks and are never part of a student briefing.
- **Fictitious data.** No real production data, real credentials or personal data ever enters
  a scenario.

Before provisioning anything, check the scope against the
[support matrix](./docs/support-matrix.md) and the
[getting-started guide](./docs/guides/getting-started.md).

## Secrets

- **Never** commit tokens, private keys, Terraform state, inventories with passwords,
  filled-in `*.tfvars`, issued WireGuard profiles or exercise evidence.
- `.gitignore` blocks the known patterns, and [gitleaks](https://github.com/gitleaks/gitleaks)
  catches the rest twice: the pre-commit hook checks each commit before it is made, and the
  required CI check `gitleaks (secret scan)` scans the whole history of every pull request.
  (GitHub's own secret scanning is not available for this private repository.)
- Dependabot alerts and security updates are enabled.
- Infrastructure secrets are generated **independently** of a scenario's public seed.

## Supported versions

While the project is in its specification phase (**M0–M1**), only `main` receives security
fixes. A stable version policy will be published with M6.

| Version | Supported |
|---|---|
| `main` (pre-release) | ✅ security fixes |
| tags `< v1.0.0` | ⚠️ best effort only |

## Reporting a vulnerability

**Do not** open a public issue for a vulnerability.

1. Use **GitHub Security Advisories** (*Security* tab → *Report a vulnerability*), or
2. email the maintainer with a sanitized diagnostic bundle.

Include the affected versions, the steps to reproduce, the impact and, if you can, a suggested
fix. **Do not** include evidence from real exercises, secrets or a step-by-step working exploit;
describe the **class** of the problem instead.

Target time for a first response: **7 days**. Disclosure is coordinated after the fix.

## Scope

In scope: the `adlab` CLI, the infrastructure code, the schemas, the containment gates, the
MCP adapter and the reference network configuration. Out of scope: the scenarios'
**intentional** weaknesses, which are the product's purpose, and third-party components
(report those upstream).
