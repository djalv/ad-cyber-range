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
