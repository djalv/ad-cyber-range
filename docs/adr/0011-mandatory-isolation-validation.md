# ADR 0011 — Isolation validation is mandatory

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

A successful ping or a single open port proves nothing about isolation, and releasing a lab to a student cannot rest on an informal check.

## Decision

Isolation validation (gates **G2a–G2f**) is **mandatory**. It combines policy inspection, route verification and connection attempts to **destinations the project controls**. `UNKNOWN` on a mandatory check blocks release, exactly like `FAIL`.

## Consequences

- (+) Release is based on evidence, with negative tests per boundary and per destination.
- (−) A containment test suite and dedicated test destinations must be maintained.

## Update — 2026-11-28 (plan day 11 review)

Practised by hand since day 9, recorded in [docs/acceptance/](../acceptance/README.md); the
automated suite comes on plan day 37.

- **The dedicated test destinations** are two diskless Alpine probes on the lab VLANs, driven over
  their serial consoles, the one path that does not cross the boundary under test.
- **The negative tests** aim at the project's own hosts (the router, Proxmox, the controller, the
  gateway). The project owns no host on the Internet, so the egress test uses a documentation
  address (TEST-NET-3), and a capture on the gateway's WAN shows that nothing left.
- **Each blocked test names the rule that dropped it** (the filter log). A "timeout" alone would
  not distinguish a drop from a broken probe; the positive tests run first for the same reason.

## Update — 2026-12-27 (plan day 37)

The suite is automated ([ADR-0028](./0028-containment-probes-expire-at-the-gateway.md)). The probes
send packets that expire at the gateway, so a test needs no destination at all. The two diskless
probes stay for tests by hand.
