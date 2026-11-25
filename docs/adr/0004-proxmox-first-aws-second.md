# ADR 0004 — Proxmox as the first backend, AWS EC2 as the second

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

The MVP has to run on an affordable homelab, and a later move to the cloud must not force anyone to relearn the CLI.

## Decision

**Proxmox VE** is the first backend (single host, cluster or multi-cluster). **AWS EC2** is the second deployment family, using native VPC, EC2 and EBS rather than Proxmox inside EC2. The choice of backend never changes the curriculum contract.

## Consequences

- (+) A cheap local path and an on-demand cloud path.
- (−) Two sets of adapters and support matrices; a scenario that depends on local network features needs a validated cloud variant or must be declared unavailable there.
