# ADR 0014 — A curriculum contract independent of the provider

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Lab definitions must not reference VM identifiers that exist only in one installation.

## Decision

The **curriculum contract** (the family manifest and its schema) is provider-independent: it references roles and capabilities, never VM IDs. The compiler resolves the manifest into backend-specific Terraform and Ansible.

## Consequences

- (+) Portability between Proxmox and AWS; each scenario can be planned, experimental, validated or retired independently of the platform version.
- (−) One extra compilation layer between the manifest and execution.
