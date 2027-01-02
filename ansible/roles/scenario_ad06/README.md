# Role `scenario_ad06` — AD-06 Locksmith exercise variants

This role applies AD-06's **variant** on top of a directory whose delegation follows its plan. As in every
family, the risk condition is confined to a `scenario_*` role (AGENTS.md, ADR-0025), and the per-run secrets
never enter the repository.

## Family at a high level

- **Theme.** The permissions of the directory: what the help desk may change against what its work needs. The
  briefing asks who can change what, where each right was set, and whether one reaches further than the work it
  was given for.
- **Secure baseline (public, in this repo).** `delegation` gives `SG-HELPDESK` three rights on the units of the
  departments, for users only: a new password, its change at the next logon, and unlocking. The help desk's own
  accounts and the administrator's are in the unit `Administration`, which nobody was given work over.
  `file_server` gives each department its documents, and `target_artifact` publishes the audited tenancy
  agreements in the folder `Tenancies`, for Legal.
- **Distractors (every variant).** Each looks like an excess and gives nothing. Human Resources decides who is on
  `DL-StaffNews`, a list that receives mail and opens nothing. The unit `Operations` has an entry of a group that
  was deleted, which consoles show as an identifier without a name. Somebody who administered the domain once
  still has `adminCount` set. That the help desk can give a new password to almost everybody is its job.

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the plan is the fix |
| `default` | [`tasks/default.yml`](tasks/default.yml) | The external assessor's group may still choose who reads the tenancy agreements |

Select one with `-e adlab_variant=hardened` or `-e adlab_variant=default`; a missing variant file is an error, never a silent skip.

## The condition (`default`)

The `default` variant leaves a membership-management right on `CN=FS-Tenancies-Read,OU=File Access` for `SG-EXTERNAL`.
It was left behind when an outside firm covered the evening shift for a year and had to add its own people to the
 tenancies read group. The firm left, but the entry stayed. A person who holds only the `assessor` account, which
belongs to `SG-EXTERNAL`, can add themselves to `FS-Tenancies-Read` and open `\\files01\Tenancies\tenancy-agreements-2026.csv`.

The fix is the `hardened` variant: the entry is gone, and only Legal reaches the tenancies through the plan.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-06/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-06/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course). It has to leave what
`scenario_ad06_variants` says of that variant, or gate G5 blocks the run.

## Gate

[`playbooks/gate_ad06.yml`](../../playbooks/gate_ad06.yml) answers G4 and G5 for this family, and
[`playbooks/retest_ad06.yml`](../../playbooks/retest_ad06.yml) says whether the exposure is gone after a
student's fix. Neither reads a list of permissions to guess what it gives
([ADR-0053](../../../docs/adr/0053-the-directory-says-what-an-account-may-change.md)):

1. [`tasks/rights.yml`](tasks/rights.yml), for both, asks the domain controller what each person may change of
   every object, and compares the answer with the plan. Somebody of each department asks, both technicians of the
   help desk, and the assessor, who stands for any other account. The retest asks two people of each department.
2. [`tasks/work.yml`](tasks/work.yml), for the gate only, makes an account in each department's unit. A
   technician does the agreed work on it and then tries to disable it, to put it into the department's group, to
   create another and to delete it. The account is gone when the task ends.
3. The questions of the role `file_server` ask for the documents, as in AD-04.

G4 fails when the help desk cannot do some of its work somewhere, when a right of the plan is missing, or when a
department cannot open its documents. G5 fails when somebody can change something that neither the plan nor the
variant gives, or cannot change what the variant says. It also checks that changes are recorded, that the target
is audited and that the distractors are in place. A passing line says only that, because who can change what is
the client's first question.

The retest accepts more than one fix: a narrower entry, one that is gone, an object that moved or a group without
members. It fails as well if somebody still opens documents through a change that was not undone.
