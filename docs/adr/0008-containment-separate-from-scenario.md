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

## Update — 2026-11-28 (plan day 11 review)

Built as decided. The controller (LXC 200) and the gateway (VM 201) sit on the management network,
in the ID range 200–209 reserved for permanent infrastructure
([network plan](../network-plan.md#proxmox-ids)). The ownership inventory, for now, is the
Proxmox pool: the automation tokens hold rights only on `/pool/adlab`, and nothing permanent is in
it. A run can therefore neither see, change nor delete them; on day 7 the Terraform token got
403 on the controller's configuration. The G2 probes (VMs 208, 209) are permanent test fixtures
on the lab VLANs. They are diskless, off outside tests, and never targets. Terraform state and
audit records will live on the controller when they exist (plan days 19 and 31).

## Update — 2026-12-28

VMs 208 and 209 are gone. Every deployment brings its own probes and removes them
([ADR-0028](./0028-containment-probes-expire-at-the-gateway.md)), and theirs held the same addresses.
