# Role `scenario_ad05` — AD-05 Sentinel exercise variants

This role applies AD-05's **variant** on top of a well-kept directory. As in every family, the risk
condition is confined to a `scenario_*` role (AGENTS.md, ADR-0025), and the per-run secrets never enter
the repository.

## Family at a high level

- **Theme.** The accounts that exist against the people who work there. The briefing asks which accounts
  can log on, whom each one serves, which rules protect it, and whether one that serves nobody can still
  be used.
- **Secure baseline (public, in this repo).** `account_lifecycle` gives every account a place, and an
  owner or an end. Whoever left is disabled, and whoever comes back every season has an account that ended
  with the last contract. The domain has a password and lockout policy, the accounts that run programs
  have a stricter one, and failed logons are recorded where they are checked.
- **The two lists.** `dc01` knows the accounts. The roster on `app01` (`app_iis`) knows the people.
  `target_artifact` publishes the audited crew records in the share `CrewRecords`, for Operations, who
  plan the crews.
- **Distractors (every variant).** Each looks abandoned or unowned, and is in order: accounts of people who
  left, closed and still in a group; accounts of people who return every season, enabled and past their
  end; an account for emergencies that nobody uses; two that run programs; and somebody of the staff who is
  on leave and therefore not in the roster.

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the accounts and their rules are the fix |

Select one with `-e adlab_variant=hardened`; a missing variant file is an error, never a silent skip.

## Writing the `default` variant

The maintainer writes it. Three files change together, and `adlab deploy` refuses the variant until the
first two do:

1. `tasks/default.yml`, which runs on `dc01`.
2. `scenarios/AD-05-sentinel/family.yaml`: add `default` to `variants`.
3. `defaults/main.yml` of this role: say in `scenario_ad05_variants` what the variant leaves. Until then
   gate G5 answers UNKNOWN for it, and the run does not open.
   - `admits`: the accounts that the plan refuses, or does not know, and the variant lets in.
   - `opens`: the accounts that open a crew record because of it and are not of Operations.
   - `rules`: what it changes of the domain's rules, by the names of `account_lifecycle_rules`.

If the variant gives an account another password, it writes it to `scenario_ad05_secrets_file`, on the
controller and readable by its owner only, and the gate and the retest log on with it. A password never
goes into the repository, a log or a description that the repository holds.

It has to leave alone what gate G4 checks: everybody who works there gets in, and the planners open the
records. It also leaves the distractors alone, except the account that it names in `admits`. Where it
changes something that `account_lifecycle` sets, the phases run again would put it back, and the variant,
which runs last, would change it once more: a second pass is then not `changed=0`, and the pull request
should say so.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-05/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-05/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course). It has to leave what
`scenario_ad05_variants` says of that variant, or gate G5 blocks the run.

## Gate

[`playbooks/gate_ad05.yml`](../../playbooks/gate_ad05.yml) answers G4 and G5 for this family, and
[`playbooks/retest_ad05.yml`](../../playbooks/retest_ad05.yml) says whether the exposure is gone after a
student's fix. Neither reads a policy and concludes that it works. Both share two task files:

1. [`tasks/requests.yml`](tasks/requests.yml) asks for the roster and for a crew record, from the
   workstation, as every account of the life cycle, somebody of each department and the assessor, and
   notes *why* Windows refuses the ones it refuses.
2. [`tasks/rules.yml`](tasks/rules.yml) makes an account on the domain controller, tries short passwords
   and wrong ones with it, and deletes it.

G4 fails when somebody who works there cannot open the roster, or a planner a record. G5 fails when an
account is answered differently from the plan and the variant, when somebody opens a record who should
not, when the rules do not stop guessing, and when the directory has an enabled account that nobody
planned. It also checks that failed logons are recorded and that the target is audited. A passing line
says only that, because the number and the names of these accounts are the client's first question.

The retest accepts more than one fix. An account that serves nobody may be disabled, given an end that has
passed, or deleted. Another password closes nothing.
