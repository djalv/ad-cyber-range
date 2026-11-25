# ADR 0017 — Typed actions, least privilege and plan-bound approval

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

The AI adapter must never offer arbitrary shell execution or generic file-system access.

## Decision

Assistant operations are **typed**, run with **least privilege** and come from an **allowlist**. Mutations need explicit **local approval**, bound to the identity, the action type, the `plan_id`, the revision, the scope, an expiry and cost limits. Any change to the plan invalidates the approval, and a message produced by an AI never counts as human confirmation.

## Consequences

- (+) Authority flows one way (client → MCP → service → engine); no exploitation tooling is exposed.
- (−) The operations contract must be versioned and reviewed.
