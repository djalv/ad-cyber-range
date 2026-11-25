# ADR 0005 — WireGuard as the default VPN

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Student access needs an authenticated channel that works without a third-party coordination service, including behind a home network.

## Decision

**WireGuard (P0)** is the default VPN: it authenticates peers by key and carries encrypted traffic. `AllowedIPs` is limited to the run's CIDRs; it is **not** a default route and does **not** replace the stateful firewall.

## Consequences

- (+) Self-contained, simple and auditable; each peer identity is bound to a `run_id`.
- (−) NAT traversal and a reachable endpoint must be handled (preflight checks the UDP endpoint).
