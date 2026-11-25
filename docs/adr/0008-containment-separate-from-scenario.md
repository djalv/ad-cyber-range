# ADR 0008 — Permanent containment, separate from the scenario

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

The containment gateway must never be part of the target set, and resetting or destroying a scenario must not rebuild or tear down the external firewall.

## Decision

The IaC controller, the containment gateway, Terraform state and audit records live **outside** the vulnerable networks. The external firewall is a **permanent** boundary, independent of any run's lifecycle.

## Consequences

- (+) The kill switch survives run failures; uninstalling the platform is a separate, higher-impact operation.
- (−) An ownership inventory is required so that permanent resources are never removed by name prefix.
