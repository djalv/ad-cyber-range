# ADR 0002 — Ansible for system configuration

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Converging AD DS, DNS, domain members, applications and synthetic data has to separate idempotent tasks from one-time creation steps.

## Decision

Use **Ansible** (the `microsoft.ad` and `ansible.windows` collections) for configuration, with playbooks composed per phase and reusable roles. The inventory is derived from the provisioning outputs.

## Consequences

- (+) Idempotency and reusable, service-oriented roles.
- (−) Fixed sleeps make runs fragile; readiness checks are required instead.
- After release, automation never undoes the student's legitimate changes.

## Update — 2026-11-29 (plan day 20): how Ansible reaches a run

- **The inventory comes from Terraform.** `terraform/stacks/run/run.sh inventory RUN_ID` writes it
  from the run's outputs into the run's directory, grouped by OS family and by role.
  Credentials stay out of it: each host's password is a reference into a separate,
  owner-only `secrets/credentials.yml`, made from the state's sensitive output (one bootstrap password
  per VM) and passed with `-e @credentials.yml`.
- **WinRM over HTTPS (5986), NTLM, through the controller's WireGuard admin peer,** and only
  while ADMIN_PATH is on (ADR-0005).
- **Certificate validation is off on this path, and only here.** Each lab VM's listener has a
  self-signed certificate that cloudbase-init generates at first boot, so there is no
  authority to check it against. The risk validation would cover, a machine impersonating the
  VM, is contained instead. The path runs inside the WireGuard tunnel, from one peer, to the
  run's own addresses, while OPNsense's ADMIN_PATH rule is on. Nothing outside the lab uses
  `ansible_winrm_server_cert_validation: ignore`. Once a run has its own certificate authority
  (AD CS, from the AD-17 family on), the inventory should trust it and turn validation on.
