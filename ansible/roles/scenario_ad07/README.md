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

Select one with `-e adlab_variant=hardened`; a missing variant file is an error, never a silent skip.

## Writing the `default` variant

The maintainer writes it. Three files change together, and `adlab deploy` refuses the variant until the
first two do:

1. `tasks/default.yml`, which runs on `app01`.
2. `scenarios/AD-07-legacy/family.yaml`: add `default` to `variants`.
3. `defaults/main.yml` of this role: say in `scenario_ad07_variants` what the variant leaves. Until then
   gate G5 answers UNKNOWN for it, and the run does not open.
   - `gives`: who can change what a service runs, and in which way, as `<service>/<way>`. The ways are `service` (the
     list of the service), `files` (its programs, their folders and the ones above) and `keys` (its entry and its
     settings in the registry). `Users` stands for everybody who logs on to the server.
   - `identities`: the services that run as somebody else than `NT SERVICE\<service>`.

The gate finds the ways by itself, wherever the variant puts a program, and it also follows a path without quotation
marks. It fails for a way that the variant does not declare, and for one that it declares and does not leave.
A program that moves takes its audit entries along: the gate looks for them where the program is now.

The briefing and the study text bind the variant in three points:

- the test copy, `RoundPlannerTest`, is installed in the same way as the round planner. The student demonstrates there and
  nowhere else;
- the way in stays as it is: the session of Operations and the assessor is not part of the condition;
- what gate G4 checks goes on: both planners plan the next morning, the other services do their work, and Operations
  reads the plans.

`legacy_service` sets the list, the folders, the keys, the path and the identity of each service. A variant that changes
one of them is undone by a second pass of that role and applied again by this one, so the second pass does not stay
`changed=0`. That is expected.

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
