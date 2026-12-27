# ADR 0029 — The engine opens access by filling two firewall tables

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

ADR-0023 gave the engine the gateway's API for what changes with every run: closing ADMIN_PATH,
the networks a student may reach, and the student's peer. Its key will live on the controller. Plan
day 38 has to decide what that key can do, because whoever steals it can do the same.

- **OPNsense grants its API by URL**, not by object. The right to toggle a rule is the right to
  toggle any rule, and the right to edit an alias is the right to rewrite `LAB_NETS`.
- **A saved change survives a restart.** A gateway that lost power during a deployment would come back
  with ADMIN_PATH open.
- **pf keeps an open connection alive** after the rule that let it in is gone (ADR-0012).

## Considered alternatives

- **Toggling the rules and rewriting an alias through the stock API.** The key could then open the lab
  to the home LAN.
- **SSH as root from the controller.** The gateway would be only as safe as the controller.
- **Two external tables and one small endpoint (chosen).**

## Decision

1. Two aliases of type *external* exist only as pf tables. **`ADMIN_OPEN`** is the source of the
   ADMIN_PATH rules, and **`RUN_ALLOWED`** is the destination of the student's rule. The rules never
   change; an empty table matches nothing. Neither table is saved, so **a restart closes both ways**.
2. **The policy sets the ceiling, not the key.** ADMIN_PATH leads only to the lab's segments, and a rule
   before the student's own blocks everything else, whatever `RUN_ALLOWED` holds.
3. The API user `adlab-engine` may call eleven exact URLs: list, add and flush on those two tables, look
   for and cut open connections, and three calls about the student's peer. It has no password.
4. The three calls are ours ([`StudentController.php`](../../networking/opnsense/StudentController.php)):
   give the peer a key, disable it, and read which key WireGuard is using. The stock call that edits a
   peer also edits its tunnel address, and with it what the gateway routes into the tunnel.
5. **Closing is checked, not assumed.** The engine empties the table, cuts the connections, and reads
   both again. If anything is left it is an error, and the operator is told.
6. The controller and the student are never in at the same time. Access opens only in READY and ACTIVE.
   Every deployment closes ADMIN_PATH however it ends, and destroying a run closes both ways first.
7. The engine trusts one certificate, the gateway's own, by its exact content. It is self-signed and
   names no address, so the name in it is not checked.
8. The student hands over a public key and gets a configuration that names the file of their private
   key. The engine never sees that key.

## Consequences

- (+) A stolen key can let the controller's and the student's tunnel addresses into the lab, and give
  the student's place to another key. It cannot open a way out of the lab or change the policy.
- (+) Nothing the engine does is written to the gateway's rules; their backup stays valid.
- (−) A file of ours runs inside OPNsense's web interface. An upgrade that changes the classes it uses
  breaks it, and access then stays closed.
- (−) One student at a time, as ADR-0005 accepted for the Basic profile.
- (−) The engine cannot work without the gateway's API, not even to destroy a run.
- (−) The certificate expires on 2027-12-28; the new one has to be copied to the controller.
