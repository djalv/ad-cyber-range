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

## Update — 2026-11-28 (plan day 11 review)

What is built fails closed by construction:

- The policy lives on the gateway, not on the controller. Nothing passes from the WAN, the tunnel
  or the lab unless a rule names it, and there is no outbound NAT.
- `vmbr1` has no uplink and no host address, so with the gateway down the lab has no route at all.
- ADMIN_PATH, the controller's way in, is off by default, and running `policy.php` again resets it
  to off.

Tearing down existing state is built for ADMIN_PATH: closing it kills the controller's states,
and on day 10 an open session was cut.

Since plan day 38 the student's access is revoked with the same teardown, and the engine reads the
gateway again to check it (ADR-0029).

Still to come:

- the kill switch test (G2e, day 38);
- the emergency runbook without the CLI (day 58).

Sensitive state is age-encrypted, and the backups hold only ciphertext
([backups](../guides/backups.md)).

Since plan day 52 `adlab gateway` applies the policy instead of `policy.php`, and keeps both ways in closed
until it has read the result back (ADR-0036).
