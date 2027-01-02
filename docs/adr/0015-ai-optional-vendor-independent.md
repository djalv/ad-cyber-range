# ADR 0015 — AI assistance is optional and vendor-independent

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Installation should be approachable for beginners, but AI can be neither a requirement nor the source of truth about security.

## Decision

**AI integration is optional** and vendor-independent; the **conventional installation (CLI/TUI) is mandatory** (AI-01). The deterministic engine stays responsible for validation, planning, execution and release. An AI's text answer is never evidence that the infrastructure is safe.

## Consequences

- (+) The platform works without AI, and the trust surface stays under control.
- (−) Two paths (with and without AI) to maintain.

## Update — 2027-01-02 (plan day 106): what was built

The assistant is an optional package (`pip install '.[assistant]'`), off until `adlab assistant setup` was answered with
a yes ([ADR-0058](./0058-the-assistants-consent-is-a-file-every-request-looks-for.md)). No other part of adlab imports
it, which the import rules check. It names no vendor: any client that speaks MCP over stdio can use it.
