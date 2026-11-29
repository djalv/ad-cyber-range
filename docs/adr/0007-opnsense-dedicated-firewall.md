# ADR 0007 — A dedicated OPNsense firewall on premises

- **Status:** Accepted; the automation clause ("through Ansible") is superseded by [ADR-0023](./0023-opnsense-automation-scripts-and-api.md)
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

The trust boundary needs a firewall that does not share rules with anything outside the project and that acts as the last barrier against a mistaken internal configuration.

## Decision

On premises, use a **dedicated OPNsense** instance automated through Ansible (the community collection, with the API validated per version). On AWS, use native controls (security groups, NACLs, routes) plus a dedicated gateway where needed.

## Consequences

- (+) Objects are namespaced per installation and run; the default-deny policy is managed as code.
- (−) A shared firewall would need extra validation; a dedicated one is the simpler and safer default.

## Update — 2026-11-28 (plan day 11 review)

Built as decided: VM 201 is dedicated to the lab and shares no rule with anything else
([as built](../../networking/opnsense/README.md)). It is not automated through the Ansible
collection: the permanent base comes from scripts run on the gateway, and per-run changes will go
through the REST API (ADR-0023). Objects are namespaced by the `adlab: ` description prefix and
the `LAB`/`RUN_SCOPE`/`VPN_*` names; per-run namespacing arrives with the engine.
