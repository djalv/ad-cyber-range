# ADR 0010 — A declarative, non-interactive interface

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

CI pipelines and automation need reproducible runs with structured output and stable exit codes.

## Decision

The CLI accepts a **configuration file** for non-interactive runs, with structured output for CI. An explicit **plan approval** mode exists, but it is never equivalent to skipping preflight.

## Consequences

- (+) Reproducible automation; choosing infrastructure is separate from executing it.
- (−) Two paths (interactive and declarative) must stay at parity.
