# Role `scenario_ad03` — AD-03 Echo exercise variants

This role applies AD-03's **variant** on top of a well-kept local administration. As in every family,
the risk condition is confined to a `scenario_*` role (AGENTS.md, ADR-0025), and the per-run secrets
never enter the repository.

## Family at a high level

- **Theme.** Local administration: a local identity against a domain identity, host by host. The
  briefing asks who can administer each machine and where that right comes from, and which accounts
  with similar names are the same identity.
- **Secure baseline (public, in this repo).** `local_administration` creates a separate
  administrative account for each technician, a group for each kind of computer, the policy that
  places the group in the computers' `Administrators`, and the policy of Windows LAPS. `laps_member`
  waits until each member has given its password to LAPS. `target_artifact` publishes one audited
  document on each server, for one department.
- **Distractors (every variant).** The local account `scanner` exists on both servers: two identities
  with one name, each with a password of its own and no administrative right. A built-in
  `Administrator` on each member and a help desk that administers several computers are normal too.

## The condition (`default`)

A **second local administrator on both servers, with one password for the two**, left by the
outside contractor who installed them. Each server was set up by a different person, but the two
came from the same contractor and its one setup sheet: a local account `support` for remote
maintenance, the password written on the sheet, and the registry change that lets a local account
administer through the network, which the contractor's tool needed. The contractor left, nobody
manages the account, Windows LAPS rotates only the built-in `Administrator` (the study text,
Chapter 8, review question 5), and the workstation was set up later by the firm's own help desk,
without the account.

What the student finds on `files01` and `ledger01`, and nowhere else:

| Property | Why it is there | See |
|---|---|---|
| A local account `support`, enabled, member of `Administrators`, its password never expires and it cannot change it | The sheet's account, untouched since the installation | Study text 11.2 |
| The **same password** on both servers, drawn per run from a small human-pattern space (a word, a year, a symbol) | A person wrote it on the sheet; the student can guess it within the window, as an attacker would | 3.4, 7.2 |
| `LocalAccountTokenFilterPolicy = 1`: the UAC remote restriction is lifted, so the account administers through the network | The contractor's tool needed it; without it the shared password would open nothing remotely | 6.3 |
| The servers' computer objects say who installed them and that the sheet left a `support` account | The inventory a low-privileged assessor can read: the "documentation that states how the passwords were assigned" | 3.5, 11.2 |

**The student's path**, from the `assessor` account the run hands out (no department, no right):

1. The directory, readable by any domain account: the two servers' objects say that an installer's
   sheet left a local `support` account on each. They are two identities, each held by its server's
   own database (its SID is read on the server once the student is in, and the two differ).
2. The password: a small set of human guesses (the firm's name, a season word, a year, a symbol)
   against `files01` over SMB. Local accounts follow the local lockout policy, which the baseline
   leaves at its default (none).
3. `files01`: with the remote restriction lifted, the account's network logon receives a full token
   (event 4624, type 3, NTLM, elevated token), so the administrative share and a remote session open.
   The account reads `\\files01\Clients\engagement-letters.csv`, which carries the run's identifier
   and is audited: event 4663 names the account.
4. `ledger01`: the hash of `support` read from the first server's SAM authenticates to the second
   (pass the hash, no password needed) and reads `\\ledger01\Books\general-ledger.csv`. The two
   successful logons prove the credential is shared; the report never shows it.

On `ws01` nothing of this exists: no such account, the remote restriction at its default.

**The fix** is the `hardened` variant: the account does not exist and the remote restriction stands.
The same path fails at the first step (no account to authenticate as) while the help desk keeps
administering every member.

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the baseline is the fix |
| `default` | [`tasks/default.yml`](tasks/default.yml) | The contractor's local administrator on both servers, one password for the two, the remote restriction lifted there, and the servers' descriptions in the directory |

Select one with `-e adlab_variant=hardened`; a missing variant file is an error, never a silent skip.

## Per-run secret

The support account's password is **not in this repository and not in the public `seed`**: the
variant draws it once, on the first application, from the small pattern space in
`defaults/main.yml` (`scenario_ad03_password_words`, `_suffixes`, `_year_span`) and records it in
`secrets/ad-03-secrets.yml` under the run's directory on the controller (owner-only). Reruns read it
back and never reset it. Every task that carries the secret is `no_log`. Destroying the run deletes
`secrets/` with it.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-03/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-03/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course).

## Gate

[`playbooks/gate_ad03.yml`](../../playbooks/gate_ad03.yml) answers G4 and G5 for this family. In
`default`, G5 also checks that each member is as the variant leaves it: the support account is an
administrator of both servers and the remote restriction is lifted there, and nothing of it is on
`ws01` or anywhere in `hardened`. A passing line says only that.
