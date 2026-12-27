# ADR 0034 — The installer applies only a plan somebody approved

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

The accounts, roles, permissions, pool and storage of `pve01` were made by hand on plan day 7, from a guide.
Another host needs the same, without typing thirty commands, and `pve01` must be recognised as finished, not
built again. An installer signs in as the host's administrator, so it can also break what is there.

## Considered alternatives

- **Terraform for the accounts too.** Its state would have to be created by importing every object of a
  finished host, and that state holds the secret of each token it makes, in clear text.
- **A script with `pveum` commands.** It runs on the hypervisor, and cannot say what it would change.
- **The lab's bridge through the API as well.** The API of Proxmox VE 9.3 has no parameter for
  `ipv6-addrgen off`, so the host would get an IPv6 address in the lab (gate G2d). It also reloads every
  interface at once, the management bridge included, and cannot arm a rollback.

## Decision

1. `adlab install` reads the host, compares it with a list in the code (`engine/installer.py`) and shows what
   differs. That is the **plan**. Its id is a digest of everything it says, except the capacity checks.
2. Nothing changes until somebody approves that id, at the prompt or with `--approve`. The plan is made again
   first, under the lock that deployments use: if the id is another one, nothing is done.
3. **There is no state file.** What exists on the host is the state, so an interrupted installation goes on by
   running it again, and a finished one has an empty plan.
4. The pool, the users and the tokens carry `[adlab:<installation id>]` in their comment. One with another
   installation's mark blocks the plan. One with no mark is **adopted**: it gets the mark and keeps the rest.
   Proxmox keeps no comment for roles, permissions and storages; those are known by their name.
5. The installer never deletes. A permission of its accounts that is not in the list is a note in the plan.
   A storage or a bridge with other settings blocks it, because something may be using it as it is.
6. The administrator's password is asked once, exchanged for a ticket, and not kept. Each token's secret goes
   from the API's answer to the secret store through a pipe.
7. The bridge is made on the host by `scripts/lab-bridge.sh`, behind a rollback timer. The plan shows it as
   "by hand" until it exists.

## Consequences

- (+) The same command installs a clean host, repairs a changed one and proves that a finished one is right.
- (+) A token that expired, or whose secret is not in the store, gets a new secret from the same command.
- (−) Run from a machine with an empty store, that also replaces the secrets the real controller uses. The
  plan says so on the token's line.
- (−) An account with a second factor cannot sign in here. It needs an API token of an administrator.
- (−) Not run on a clean host yet: only against an imitation of the API, and as a plan against `pve01`.
