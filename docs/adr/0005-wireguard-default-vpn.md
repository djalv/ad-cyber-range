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

## Update — 2026-11-28 (plan day 11 review)

Built on day 10 ([as built](../../networking/wireguard/README.md)), with two deviations that the
Basic profile allows for now:

- **The student peer is not bound to a `run_id` yet.** One student and one run at a time share
  the static peer `student`; what a run allows is the `RUN_SCOPE` alias, rewritten per run.
  Per-run peers and their revocation come with the engine (plan day 38).
- **The controller is a peer too** (`admin-controller`), reaching the lab only while ADMIN_PATH is
  open (ADR-0012).

The endpoint is on the home LAN, so the Basic profile needs no NAT traversal; the preflight still
checks the UDP endpoint (plan day 47). The decision itself held under test (N-01): a client that
routed `0.0.0.0/0` into the tunnel still reached only `RUN_SCOPE`.

## Update — 2026-12-27 (plan day 38)

The peer `student` keeps its address and takes the key of whoever a run is opened to
(`adlab vpn export`). Revoking it disables the peer
([ADR-0029](./0029-the-engine-opens-access-through-two-tables.md)).
