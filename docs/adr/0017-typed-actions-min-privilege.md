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

## Update — 2027-01-02 (plan day 106): what was built

Plans are made again and not stored ([ADR-0057](./0057-a-plan-is-made-again-and-not-stored.md)). A client may ask for
one action, `deploy`, if the operator agreed to that. Only `adlab approve`, at a terminal, allows it
([ADR-0059](./0059-a-client-asks-and-a-person-at-the-terminal-allows.md)).
