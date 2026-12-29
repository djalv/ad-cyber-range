# ADR 0036 — The gateway's policy is applied as a transaction that fails closed

- **Status:** Accepted
- **Date:** 2026-12-29
- **Deciders:** Platform maintainer

## Context

`wireguard.php` and `policy.php` built the gateway's base on plan days 9 and 10 (ADR-0023). They could be run
again, but they said nothing about what they would change, took no backup, wrote over an object somebody had
edited, and could stop between two saves with the lab half configured. Nothing compared what pf had loaded
with what they meant.

Specification §13.5 asks for a transaction in phases, with a backup, read-back and marks of ownership. A
second run must change nothing, and an interruption at any point must leave no way into the lab open.

## Considered alternatives

- **The REST API.** The engine's API user may touch two tables and one key (ADR-0029). Writing the policy
  would need a key with rights over the whole firewall, kept on the controller for good.
- **The scripts, with a plan added to each.** The decisions would stay in PHP, on the gateway, where no test
  of this repository runs.
- **Restoring a generated `config.xml`.** One atomic step, but it replaces everything, including what the
  installer does not own, and needs every secret of the gateway on the controller.

## Decision

1. `adlab gateway` compares the gateway with the policy in `engine/gateway_policy.py`, shows a plan and applies
   only the plan somebody approved. The plan, its id, the mark `[adlab:<installation id>]` and "no state file"
   are those of ADR-0034. `policy.php` and `wireguard.php` are gone, so there is one source.
2. **The gateway's side is one program**, `networking/opnsense/gateway.php`. It travels over SSH with every
   request, uses OPNsense's own models and leaves nothing behind. It decides nothing.
3. **The administrator's SSH key is lent, not stored**: the command runs on the controller, with the key in the
   maintainer's agent (`ssh -A`). The engine never uses this path.
4. **What is not ours is never corrected.** An object with our name, no mark and other settings blocks the
   plan, and so does one with another installation's mark. One that is already right is adopted. A marked
   object that the policy does not name any more is removed. The interfaces and VLANs are only checked:
   a mistake there cuts the connection that would repair it.
5. **The phases**, after the plan (discovery):

   | Phase | What happens |
   |---|---|
   | Protection | Encrypted copy of `config.xml`; the rules that let somebody into the lab and the student's peer are disabled, the tables emptied, the connections cut |
   | Configuration | The changes are saved, one kind at a time, with those rules still disabled |
   | Application | Everything is loaded, with OPNsense's own 60-second rollback armed |
   | Verification | Saved objects, loaded rules and their order, tables, interfaces and listeners are read back; only then is the rollback cancelled |
   | Release | Those rules are enabled and everything is read back again; the tables stay empty |

   So the ways in are closed on the gateway itself, not by the controller being alive.
6. **A record on the controller** (`gateway/changes.jsonl`, next to the runs) says which phase started and
   ended. While a change is unfinished, `adlab deploy` and `adlab vpn export` refuse. Running the command again
   finishes it; `--restore` puts back the configuration from before the first attempt.
7. An existing run blocks the plan: its gate G2 passed with the policy as it is.
8. **A step answers only when its result is final**: the configuration is on the disk, and the aliases' tables
   are filled. OPNsense leaves both for later, so a power cut could undo a change that was reported as done.

## Consequences

- (+) `adlab gateway --plan` answers whether the gateway still has its policy, rule by rule and in order. This
  is the comparison that ADR-0028 said was missing.
- (+) The rules, their order and every interruption are tested without a gateway.
- (−) The student's peer is disabled by each change. The next `adlab vpn export` enables it.
- (−) The program uses OPNsense's internals. The plan is blocked on any version outside 26.1, and says so if
  it is another 26.1 than the tested one.
- (−) OPNsense's rollback brings back the rules only, not the aliases. That is enough here, because the rules
  it goes back to are the closed ones of the protection phase.
- (−) The savepoint that OPNsense 26.1.6 names itself cannot be rolled back to: it rounds the time that names
  the backup, and then finds no such file. We give it the file's own name.
- (−) Only one rollback can wait at a time on the gateway. Each attempt calls off whichever is waiting, so do
  not run this while somebody tries out rules behind the web UI's own savepoint.
- Rehearsed on a disposable gateway, with the connection, the process and the power lost at 26 moments
  ([record](../acceptance/2026-12-29-gateway-policy-transaction.md)).
- Gates: a deployment runs G2 before anyone is let in, so the first run after a change tests the new policy.
