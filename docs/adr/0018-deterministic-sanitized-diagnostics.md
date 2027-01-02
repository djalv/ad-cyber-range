# ADR 0018 — Deterministic, sanitized diagnostics

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Logs, resource names and third-party messages must be treated as untrusted data, and Blind or Exam mode must not leak the answer key through the AI.

## Decision

Diagnostics handed to the AI are **deterministic** and **sanitized** on the controller: no passwords, keys, state files, complete VPN configurations or raw log dumps. The MCP server applies closed schemas, size limits and allowlists, and rejects arbitrary paths and external URLs. In Blind and Exam modes, the private manifest, the revealing seed and the answer key are **never** exposed (AI-05, AI-06).

## Consequences

- (+) A smaller prompt-injection surface and intact teaching value.
- (−) A sanitization layer to maintain and test (AI-04 to AI-06).

## Update — 2027-01-02 (plan day 106): what was built

Every diagnostic has a code, and its texts are sanitized in one place
([ADR-0055](./0055-a-diagnostic-has-a-code-and-leaves-clean.md)). Whether a failed operation may be tried again is a
rule too, and the bundle of an issue has the same content ([ADR-0060](./0060-the-engine-says-whether-to-try-again.md)).
