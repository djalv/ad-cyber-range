# ADR 0007 — A dedicated OPNsense firewall on premises

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

The trust boundary needs a firewall that does not share rules with anything outside the project and that acts as the last barrier against a mistaken internal configuration.

## Decision

On premises, use a **dedicated OPNsense** instance automated through Ansible (the community collection, with the API validated per version). On AWS, use native controls (security groups, NACLs, routes) plus a dedicated gateway where needed.

## Consequences

- (+) Objects are namespaced per installation and run; the default-deny policy is managed as code.
- (−) A shared firewall would need extra validation; a dedicated one is the simpler and safer default.
