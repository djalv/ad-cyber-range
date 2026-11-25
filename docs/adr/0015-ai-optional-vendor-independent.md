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
