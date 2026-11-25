# ADR 0003 — Packer for base images

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Windows and Linux templates must be versioned, generalized and ready for bootstrap, built from legally obtained media.

## Decision

Use **Packer** for base images. Every approved template gets an **immutable identifier**; updating an image produces a new revision instead of silently replacing the old one. The project never redistributes ISOs or license keys.

## Consequences

- (+) A working, reasonably hardened base; teaching differences belong to scenario roles, not to permanently fragile images.
- (−) The operator supplies valid media and licenses; plugin versions are pinned before an installer is published.
