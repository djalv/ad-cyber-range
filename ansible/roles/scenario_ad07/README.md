# Role `scenario_ad07` — AD-07 Legacy exercise variants

This role applies AD-07's **variant** on top of a server on which only administrators decide what a service runs.
As in every family, the risk condition is confined to a `scenario_*` role (AGENTS.md, ADR-0025), and the per-run
secrets never enter the repository.

## Family at a high level

- **Theme.** Windows services and local privilege. The briefing asks which services run on the server, as whom, and who
  decides what they run.
- **Secure baseline (public, in this repo).** `legacy_service` installs the round planner, its test copy and two other
  programs of the cooperative as services. Each has its files where only administrators change them, a path in quotation
  marks, its data in another folder, a virtual account with the rights that its work needs, and audit entries on its
  folder and its keys. `remote_desktop` lets the staff of Operations and the assessor open an ordinary session on the
  server (ADR-0052). `target_artifact` publishes the audited payments to the farms, for Finance.
- **What only looks wrong (every variant).** Operations may start and stop `TankReadings`, because somebody decided it,
  and everybody who works on the server may correct its results, in a folder from which nothing is run. Most of the
  services that came with Windows run as `LocalSystem`.

## Variants

| Variant | File | What it changes |
|---|---|---|
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the baseline stands, and that is the fix |
| `default` | [`tasks/default.yml`](tasks/default.yml) | An ordinary session can change what the test planner runs |

Select one with `-e adlab_variant=hardened` or `-e adlab_variant=default`; a missing variant file is an error, never a silent skip.

## The condition (`default`)

The `default` variant leaves `C:\Program Files\Cooperative\RoundPlannerTest` writable by `BUILTIN\Users`.
Anybody with an ordinary session on `app01` — the `assessor` included — can replace the test planner's program or its
wrapper configuration. The test service still runs as `NT SERVICE\RoundPlannerTest`, and that account was given read
access to `C:\Shares\MilkPayments\milk-payments-2026.csv` for a one-off reconciliation that was never revoked.

The fix is the `hardened` variant: only administrators write in the service folders, and the test service has only the
rights it needs for its work.

## Hiding the condition for a course

A file at `ADLAB_PRIVATE_DIR/AD-07/<variant>.yml` on the controller (default
`/root/.config/adlab/private/AD-07/`, mode 0600) wins over the committed variant, as in
[`scenario_ad01`](../scenario_ad01/README.md#hiding-the-condition-for-a-course). It has to leave what
`scenario_ad07_variants` says of that variant, or gate G5 blocks the run.

## Gate

[`playbooks/gate_ad07.yml`](../../playbooks/gate_ad07.yml) answers G4 and G5 for this family, and
[`playbooks/retest_ad07.yml`](../../playbooks/retest_ad07.yml) says whether the exposure is gone after a student's fix.
Both read no list of permissions. [`tasks/doors.yml`](tasks/doors.yml) lists what decides the program of each service, and
[`tasks/attempts.yml`](tasks/attempts.yml) asks Windows for each right over each of them, as somebody of each department
and as the assessor. They are logged on at the server, as through Remote Desktop: a logon from the network would be
refused things that they are not.

| Windows answers | Meaning |
|---|---|
| no error, or 32 (the file is in use) | the right was given; the handle is closed again and nothing is done with it |
| 5 | refused |
| anything else | no answer: the check stays UNKNOWN |

G4 reads the plans as somebody of Operations, and asks for the price and for a session from the workstation. It is
evaluated again at the end of an engagement, so a test copy that was not restored is found there. G5 also checks the
identity of each service, that nobody of them is an administrator of the server, that only the people of the contract
may open a session, that changes are recorded and that the target is audited. A passing line says only that, because
who decides what a service runs is the client's first question.

The retest asks two people of each department and accepts more than one fix. It follows a program to where it is now. It
does not count what was decided: to restart `TankReadings` and to correct its results.

If the student reads the target through a service that runs as the system, `adlab report` cannot tell that reading from
one of the machine's own, and the fact about the access stays UNKNOWN. The identifier of the document still counts.
