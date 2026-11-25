# ADR 0006 — Tailscale and Headscale as optional backends

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Some installations prefer a managed mesh, but the P0 path must not depend on one.

## Decision

**Tailscale (P1)** and **Headscale (P2)** are optional access backends for later phases, subject to the same acceptance tests (routing, authentication, revocation, behavior when the control server is unavailable). They are not drop-in replacements for WireGuard.

## Consequences

- (+) More connectivity options (subnet routers, grants and ACLs).
- (−) They depend on a coordination service and relays, and need SNAT behavior and source hiding validated.
