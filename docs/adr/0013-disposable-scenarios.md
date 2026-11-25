# ADR 0013 — Disposable scenarios

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Changes made during an exercise must not linger, and rebuilding has to start from trusted images rather than from compromised machines.

## Decision

Every exercise is a **disposable instance**. In the first version, `reset` recreates the machines from approved images and reapplies the logical configuration; snapshot restore is a later optimization. Rolling back a single domain controller is never assumed to restore the whole instance.

## Consequences

- (+) Reproducibility and a clean slate between runs.
- (−) Recreation takes time; blue-green changes the storage assumptions, since two instances coexist.
