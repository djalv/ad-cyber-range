# ADR 0012 — Fail closed, with verifiable revocation

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

An orchestration failure must never make the lab reachable from a real network, and revoking access has to be provable.

## Decision

**Fail closed**: if the controller, the VPN or the gateway goes down, traffic **stays** blocked. Revoking a peer or an identity is **verified** (G2b, N-02): new flows are blocked and existing state is torn down. Sensitive state is encrypted and never included in a briefing.

## Consequences

- (+) A dependable kill switch; reopening access requires passing G2 again.
- (−) The emergency procedure must work without the CLI, and it must be tested on a small scenario.
