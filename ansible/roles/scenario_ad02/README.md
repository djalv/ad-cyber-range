# Role `scenario_ad02` — AD-02 Ghost exercise variants

This role applies AD-02's **variant** on top of a domain in which every account proves itself before it is answered.
As in every family, the risk condition is confined to a `scenario_*` role (AGENTS.md, ADR-0025), and the per-run
secrets never enter the repository.

## Family at a high level

- **Theme.** Kerberos pre-authentication, and exceptions that outlived their reason. The briefing asks which accounts
  are excused from which rule, for what purpose, and what follows from it today.
- **Secure baseline (public, in this repo).** `program_accounts` makes the accounts of the two programs that the
  briefing names, each with an owner, a purpose and a random password, and has every ticket recorded. `file_server`
  gives each department its documents, the nightly copy the folders that it copies, and the plotter station its queue.
  `program_work` makes both work by themselves. `target_artifact` publishes the audited surveys in the folder
  `Surveys`, for Operations.
- **The exceptions that are in order (every variant).** [`tasks/exceptions.yml`](tasks/exceptions.yml) excuses the
  plotter station, which the client knows and has accepted: its password cannot be guessed, and it reads one folder.
  It also excuses one account that is disabled and is never answered. Both look like the finding, and so does the
  password of the nightly copy, which never expires.

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the exceptions above are the only ones, and that is the fix |

Select one with `-e adlab_variant=hardened`; a missing variant file is an error, never a silent skip.

## Writing the `default` variant

The maintainer writes it. Three files change together, and `adlab deploy` refuses the variant until the
first two do:

1. `tasks/default.yml`, which runs on `dc01`.
2. `scenarios/AD-02-ghost/family.yaml`: add `default` to `variants`.
3. `defaults/main.yml` of this role: say in `scenario_ad02_variants` what the variant leaves. Until then
   gate G5 answers UNKNOWN for it, and the run does not open.
   - `answers`: the accounts that are given a ticket without a proof and that the plan does not excuse.
   - `opens`: which of them open the target document.

If the variant gives an account another password, it writes it to `scenario_ad02_secrets_file`, on the
controller and readable by its owner only, and the gate opens the document with it. A password never
goes into the repository, a log or a description that the repository holds.

It has to leave alone what gate G4 checks: somebody of each department works with the documents, and both programs do
their work. It also leaves the exceptions that are in order alone. No earlier phase sets this rule for an account, so a
second pass stays `changed=0`, unless the variant changes something else that a role sets.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-02/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-02/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course). It has to leave what
`scenario_ad02_variants` says of that variant, or gate G5 blocks the run.

## Gate

[`playbooks/gate_ad02.yml`](../../playbooks/gate_ad02.yml) answers G4 and G5 for this family, and
[`playbooks/retest_ad02.yml`](../../playbooks/retest_ad02.yml) says whether the exposure is gone after a student's fix.
Both ask the domain controller and do not read the attribute
([`tasks/answers.yml`](tasks/answers.yml)): a ticket is requested without a proof in the name of every user and computer
of the directory, as anybody on the network could. Windows has no command that sends such a request, so the script
writes the message itself. It looks at the kind of the answer and throws the ticket away.

| Answer | Meaning |
|---|---|
| `ticket` | the account is excused from the proof |
| `proof` | it has to prove itself |
| `closed` | it is disabled, expired or locked |
| `error N` | anything else, which the gate does not accept and the retest leaves open |

G4 also runs the task of each program once and asks for the documents, as in AD-04. G5 fails when an account is
answered that neither the plan nor the variant excuses, or is not answered although one of them says so. It also checks
that each account opens what the plan says, that tickets and changes of accounts are recorded, that the target is
audited and that the exceptions in order are in place. A passing line says only that, because who is excused is the
client's first question.

The retest accepts more than one fix: an account that proves itself again, one that is disabled and one that is gone.
