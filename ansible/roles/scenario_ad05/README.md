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
| `default` | [`tasks/default.yml`](tasks/default.yml) | An account of somebody who left is re-enabled for the new season |

Select one with `-e adlab_variant=hardened` or `-e adlab_variant=default`; a missing variant file is an error, never a silent skip.

## The condition (`default`)

The `default` variant re-enables the first account in the `Departed` OU (`{{ scenario_ad05_cycle.departed[0].sam }}`).
The crew office asked IT to "reopen the old coordinator's account for the new season"; IT did it from the departure
list without checking that the person had actually left. Because the account is still in the `Operations` group, it can
open the crew records in `\\app01\CrewRecords`.

The fix is the `hardened` variant: the account stays disabled, as `account_lifecycle` made it.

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
