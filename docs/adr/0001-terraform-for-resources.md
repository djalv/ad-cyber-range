# ADR 0001 — Terraform for infrastructure resources

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

VMs, disks and networks must be created and removed declaratively, auditably and reproducibly, without tying scenario logic to resource creation.

## Decision

Use **Terraform** as the provisioning layer (the `bpg/proxmox` provider and AWS). A module knows nothing about the exercise or its expected answers; it receives a VM description: role, image, CPU, RAM, disk, networks, target and `run_id`.

## Consequences

- (+) A plan before every apply, auditable state and a reliable destroy.
- (−) State is sensitive: it must be protected at rest and is never handed to the student (see ADR-0012).
- Changes the student makes inside a VM are **not** tracked by Terraform.
