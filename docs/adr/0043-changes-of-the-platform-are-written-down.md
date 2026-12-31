# ADR 0043 — Changes of the platform are written down, and uninstalling removes only what is marked

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

`adlab install` compares the host with the installation file, so an installation that was interrupted goes on
with whatever is missing. That comparison cannot see everything. When Proxmox gives a token another secret, the
old one stops working at once. If the installer is killed before it stores the new one, the store has a secret, the
host has a token that has not expired, and nothing looks wrong. Nothing stopped a run from starting in the
middle of a half-finished installation either.

Two operations of the specification (§13.7) were missing. After an update of the code, somebody had to know
that `adlab install` was due, and run records of the first version were only read thanks to a special case. And
nobody could remove the platform from a host except by hand.

## Considered alternatives

- **Resume from the last recorded phase.** The record may be ahead of the host or behind it. The specification
  asks for the observed state, and ADR-0036 already works that way for the gateway.
- **Rewrite old documents as soon as they are read.** `adlab status` would then change files, and a mistake in a
  migration would reach every record without a backup.
- **Let `adlab uninstall` remove everything the installer makes by its name.** Roles, the storage and the bridge
  cannot carry a mark, and a host may have had them before.

## Decision

1. Every phase of `install`, `upgrade` and `uninstall` is written to a record before it starts and after it ends,
   as for the gateway. The next plan still comes from the host. The record adds what the host cannot tell: a
   token's secret that may not have reached the store is replaced.
2. While a change is unfinished, `deploy`, `reset`, `next` and `vpn export` refuse, and `adlab doctor` fails. The same
   command run again finishes it, and says so in its plan even when nothing else is missing.
3. `installation.yaml` and the run records have a schema version, and `adlab.engine.migrations` a step from
   each version to the next. An old document is migrated in memory whenever it is read. One that a newer version
   wrote is refused.
4. `adlab upgrade` rewrites those documents after an encrypted backup of all of them, and then does what
   `adlab install` would, from one plan. It refuses while a run exists.
5. `adlab uninstall` removes accounts and the pool only if they carry the installation's mark. It removes a
   template only if the image catalog recorded it and it is unaltered, and a base only if a recorded release was
   made from it. The plan says why each other thing stays. Somebody has to type the installation's name, so
   there is no option for scripts.
6. It leaves the gateway as it is, closed. Taking a containment policy apart rule by rule could open it, and gains
   nothing over removing its VM.

## Consequences

- (+) An interruption at any request to the host is finished by the next run of the command; a test does it for
  each of them.
- (+) A new version can change a document's shape without a special case in the code that reads it.
- (−) A build that fails keeps every run from starting, also of families that do not use that image. Declaring
  the old template again and running `adlab install` ends it.
- (−) A release that was uninstalled is never built again under its name: reinstalling needs the next revision.
- (−) The backup is restored by hand.
