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
