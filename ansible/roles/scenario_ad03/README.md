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

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the baseline is the fix |
| `default` | `tasks/default.yml`, **not written yet** | The condition that the briefing asks the student to assess |

Select one with `-e adlab_variant=hardened`; a missing variant file is an error, never a silent skip.

## Writing the `default` variant

The maintainer writes it. Three files change together, and `adlab deploy` refuses the variant until
the first two do:

1. `tasks/default.yml`, which runs on the three members after the distractors. A task that needs the
   directory delegates to `groups['dc'][0]`.
2. `scenarios/AD-03-echo/family.yaml`: add `default` to `variants`.
3. `ansible/playbooks/gate_ad03.yml`: say what the variant leaves on each member, in
   `gate_ad03_administrators`. Until then gate G5 answers UNKNOWN for it, and the run does not open.

It has to leave alone what gate G4 checks: each department reads its document, and each technician
administers the computers they look after. A password that it draws goes under `secrets/` in the run's
directory, as `defaults/main.yml` does for the printer's account: destroying the run deletes it.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-03/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-03/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course).

## Gate

[`playbooks/gate_ad03.yml`](../../playbooks/gate_ad03.yml) answers G4 and G5 for this family.
