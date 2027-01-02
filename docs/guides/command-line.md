# The command line, for people and for scripts

## Exit codes

| Code | Meaning | Examples |
|---|---|---|
| `0` | It did what you asked, or has nothing bad to report | a run is READY; `adlab status` with no active run |
| `1` | It ran and found a problem | a gate failed; a deployment stopped half-way; an invalid manifest or installation file; `adlab doctor` finds the platform not ready |
| `2` | It could not run, or refused to | an unknown run or option; `adlab next` while a session is open |

After a `1` from `deploy`, `reset`, `next` or `destroy`, something may have been created: look at
`adlab status`. After a `2` from one of them, nothing was changed.

`adlab status` reports a failed run and exits with `0`, because the report itself went well. A script
reads the run's `state`.

## JSON

Every command that only reads takes `--json`, and so does `adlab init --config`. The object goes to the standard output, and messages about
errors go to the standard error, so the two never mix.

| Command | Object |
|---|---|
| `adlab version` | `version` |
| `adlab catalog` | `families[]`: the catalog's entry, `fits` (`true`, `false`, or `null` when nobody can tell) and `note` |
| `adlab doctor` | `ready`, `checks[]`: `name`, `verdict`, `detail`, `mandatory`, `fix`, `code`, `subject` |
| `adlab init --config FILE` | `path`, `changed`, `previous` (where the replaced file is), `errors[]` |
| `adlab install --plan` | `plan_id`, `installation_id`, `endpoint`, `changes[]`: `action`, `wanted`, `found`; `blockers[]`, `notes[]`, `checks[]` |
| `adlab images list` | a list: `record` (`release`, `node`, `vm_id`, `storage`, `built_at`, `evaluation_end`, `sources[]`, `fingerprint`, …), `is_declared`, `families[]` |
| `adlab gateway --plan` | the same keys, for the gateway; `checks[]` is empty |
| `adlab upgrade --plan`, `adlab uninstall --plan` | the same keys as `adlab install --plan`; for `uninstall`, `checks[]` is empty |
| `adlab validate` | `valid`, `files[]`: `path`, `errors[]` |
| `adlab plan` | `run_id`, `scenario`, `revision`, `domain`, `minutes`, `memory[]` for each node, `room`: `fits` (`null` when nobody can tell) and `note`, `vms[]` |
| `adlab status` | `null` with no active run; otherwise `run_id`, `mode`, `scenario`, `state`, `access`, `failure`, `resumable`, `history[]`, `gates[]`, `steps[]`: `name`, `started_at`, `ended_at` (`null` if it never ended), `failure`, `code`; `images` and `tools` (name to VM id, name to version), `used_resources[]` |
| `adlab diagnostics show` | `operation`, or `null` ([schema](../../schemas/operation.schema.json)), whose `retry` says whether it may be tried again; `diagnostics[]` ([schema](../../schemas/diagnostic.schema.json)) |
| `adlab assistant status` | `roles[]`: `role`, `enabled`, `mode`, `enabled_at`, `configs[]`, `last_call`: `at`, `client`, `operation`, `is_error`; `request`: what waits for `adlab approve`, or `null` |
| `adlab runs` | `runs[]`, the newest first: `run_id`, `mode`, `scenario`, `variant`, `state`, `outcome`, `started_at`, `minutes_to_ready` (`null` if it never was), `minutes` |
| `adlab logs RUN` | `run_id`, `logs[]`: `phase`, `updated_at` |
| `adlab logs RUN PHASE` | `run_id`, `phase`, `text` |

A key may be added in any version. Removing or renaming one is noted in the changelog. Times are in UTC.

```bash
adlab status --json | jq -r .state
adlab status --json | jq -r '.gates[] | select(.verdict != "PASS") | "\(.gate) \(.id)"'
adlab catalog --json | jq -r '.families[] | select(.fits) | .id'
```

## Install step by step

`adlab wizard` does what `adlab init` and `adlab install` do, on one screen after the other, and is the way to
start if you never installed a lab. It needs a terminal and the `tui` extra (`pip install -e ".[tui]"`), and
runs on the controller:

```bash
adlab wizard            # asks, shows the file and the plan, and applies the plan you approve
adlab wizard --replace  # the same, when there is an installation file; a copy of the old one stays
```

| Step | What it shows | What it asks |
|---|---|---|
| 1. Provider | what each choice's support is | the host and an administrator; the password is used once and not kept |
| 2. Discovery | the host, its storage and the tools here | a name for the installation, and the node |
| 3. Resources | CPU, memory and templates | the memory runs may use, the templates, and the password of the image builds |
| 4. Network | the lab's bridge, addresses, names and clock | the machines no run may ever reach |
| 5. Access | the VPN | where students connect from |
| 6. Firewall | the gateway's API | what contains the lab, and the gateway's API key |
| 7. Plan | the file, then what would be done to the host | whether to write the file |
| 8. Approval | the plan's id | a yes to that plan, and to each license |
| 9. Validation | what `adlab doctor` says | nothing |

- **Next** is Ctrl+N, **Back** is Ctrl+P and keeps your answers, and Ctrl+Q leaves. Until step 7 nothing is
  written, and until you approve nothing changes on the host.
- Something nobody implemented yet is on the list with its status and cannot be chosen.
- After the approval the wizard closes and the installation goes on in the terminal, where Ctrl+C stops it.
  `adlab install` goes on from there.
- Secrets go to the secret store when the file is written. One that is stored already is not asked for.
- It does not configure the gateway: run `adlab gateway` once it exists.

## Describe the installation

`~/.config/adlab/installation.yaml` (or `ADLAB_INSTALLATION_FILE`) names the hosts, the templates and the
machines no run may reach. It holds no secret, so it can be versioned:

```bash
adlab init                             # asks, shows the file, and writes it if you say yes
adlab init --config installation.yaml  # validates a file and installs it as it is, comments included
```

- With the environment loaded, `adlab init` first looks at the host and at this machine, says what it found in
  six steps, and offers it as the default answers. It only reads. What it did not find, or may not read, has
  no default: you have to say it. Only an image that nobody built has one, its first release, because
  `adlab install` can build it. Nothing can be discovered without credentials, and then it only asks.
- It cannot know your personal machines. Add each one that no run may ever reach.
- The same file again changes nothing. A different one needs `--replace`, which keeps the old file beside
  the new one, and is refused while a run is active.
- A file is checked against `schemas/installation.schema.json`, then against what this version can do. A
  choice that the schema names but nothing implements yet, such as `provider: aws`, is refused.
- Errors name the place and the rule, never the value: it could be a password pasted by mistake.

## Check the platform

`adlab doctor` changes nothing and can run at any time. On the controller, load the environment first
([getting started](./getting-started.md#deploy-a-run)): it asks with the engine's own credentials, so it
sees what a deployment would see.

| Check | Passes when |
|---|---|
| `python module: …`, `catalog` | the software is complete |
| `installation` | the installation file is valid |
| `proxmox api` | the API answers the engine's token at the declared address, and its certificate is trusted and valid for three more weeks |
| `proxmox rights` | the token has what the engine needs, and nothing else |
| `memory of NODE` | the node has the memory the file declares, and what a run may take is free |
| `storage of NODE` | the storage takes VM disks and has 20% free, or what the installation file asks for |
| `templates of NODE` | each declared template, and the containment probe's, is on that node exactly as it was recorded, and its evaluation has not ended; a warning starts 21 days before |
| `tools` | Terraform, Ansible, age, WireGuard and SSH are installed, in the versions of the [support matrix](../support-matrix.md); another version is a warning |
| `gateway api` | the gateway answers the engine's API user; it also says which ways into the lab are open |
| `tunnel` | the gateway answered the controller's WireGuard in the last three minutes, so its UDP endpoint is reachable |
| `routes` | the lab's networks go only into the tunnel, and no other route overlaps the lab or the VPN |

`FAIL` means wrong, and `UNKNOWN` that nobody could tell. Both make the platform not ready: missing
information is never taken as a yes. `WARN` deserves a look and blocks nothing.

## Prepare the host

`adlab install` makes what the platform needs on Proxmox: the pool, the roles, the two automation users with
their tokens and permissions, and the storage of the image builds
([what and why](./proxmox-automation-account.md)). Then it makes the [images](#build-the-images). Write the
installation file first (`adlab init`), and run it on the controller:

```bash
adlab install --plan               # shows the plan and its id, changes nothing
adlab install                      # shows it, asks, and applies it
adlab install --approve PLAN_ID    # applies that plan, and refuses if the host changed since
adlab install --user me@pam!setup  # with an administrator's API token, if the account has a second factor
```

It asks for the password of `root@pam`, uses it once and does not keep it. In a pipeline, where there is no
terminal, it reads the password from the standard input. It is never an option of the command, which any
process could read.

| In the plan | Meaning |
|---|---|
| `create` | it does not exist |
| `change` | it exists with other settings, which the next line shows |
| `adopt` | it is right, and gets this installation's mark in its comment |
| `by hand` | the installer cannot do it safely; the line says what to run |
| `note:` | something it found and will not touch |
| `blocked:` | why nothing can be applied yet |

A finished installation answers `nothing to change`. It exits with `1` if something is blocked or still has to be done by hand.

## Build the images

Runs are made from templates, and `adlab install` builds the ones that the installation file declares and the
host does not have: Packer installs Windows from its media, updates it and generalizes it, and the result is
checked and recorded in the image catalog. A release never changes
([ADR-0041](../adr/0041-an-image-catalog-for-each-installation.md)).

1. Load the environment first ([getting started](./getting-started.md#deploy-a-run)): Packer's token and the
   build password are in the secret store. On a new host, `adlab install` creates that token, and you create the
   password without seeing it: `echo "$(openssl rand -base64 24)aA1!" | adlab-secrets set WINDOWS_BUILD_PASSWORD`.
   Load the environment after that, and run it again.
2. `adlab install --plan` names what is missing. This project does not distribute media: download each file from
   the page that the plan gives, and put it on the node's storage `local` under the name it gives.
3. `adlab install` asks whether you accept Microsoft's evaluation terms. With `--approve`, say so with
   `--accept-licenses`.

The updates of a base take an hour or more, so it is used for a week. The plan shows if it will be built again,
and each step says where Packer's log is. No other `adlab` operation can start meanwhile, and no run may exist: a
build needs its memory. The containment probe's template comes from a script, and the plan gives the command.

To build a new revision, for example because an evaluation ends, declare the next VM ID in the installation file
(`win11-ent: 9012` is `win11-ent-r002`) and run `adlab install`. The old release stays until you remove it:

```bash
adlab images list                    # every release, when it expires and which families use its image
adlab images remove win11-ent-r001   # asks, and destroys the template; its record stays
```

| `adlab doctor` or a run says | Do |
|---|---|
| `is not in the image catalog` | run `adlab install`: it checks the template and records it |
| `was altered`, `is missing` or `its evaluation ended` | declare the next revision and run `adlab install` |

## Prepare the gateway

`adlab gateway` does the same for OPNsense: the containment policy and the tunnel, from a plan with an id. It
signs in with your SSH key, so run it on the controller from an `ssh -A` session, with the environment loaded.
The words of the plan are those above, plus `remove`: something this installation made that the policy does not
need any more.

```bash
adlab gateway --plan      # is the gateway as it should be?
adlab gateway             # shows the plan, asks, and applies it with the lab closed
adlab gateway --restore   # undoes a change that stopped half-way
```

A change that stopped answers with `2` and leaves the lab closed: until it is finished or undone,
`adlab deploy` and `adlab vpn export` refuse. The [gateway's guide](../../networking/opnsense/README.md) has the
rest.

## Upgrade the platform

After you update the code on the controller, bring the installation to the same version:

```bash
git pull && pip install -e ".[runner,tui]"
adlab upgrade --plan    # which files are older, and what adlab install would do
adlab upgrade           # shows it, asks, and applies it
```

It takes the options of `adlab install`, and one approval covers everything in the plan. First it keeps an
encrypted copy of the installation file, the run records and the image catalog in the secret store
([backups](./backups.md)). It also deletes the confidential files that older versions left of destroyed runs. It refuses while a run exists, so destroy the run first. It does not touch the gateway:
run `adlab gateway --plan` afterwards.

## Remove the platform from a host

`adlab uninstall` removes what this installation made on Proxmox: its templates, tokens, users and pool. Another
build of the templates takes hours, and there is no way back.

```bash
adlab uninstall --plan   # what would go, and why everything else stays
adlab uninstall          # shows it, and asks you to type the installation's name
```

- It only removes what carries the installation's mark, and templates that the image catalog recorded and nobody
  altered since. The roles, the storage `adlab-build` and the bridge cannot carry a mark, so they stay. Remove them by
  hand if nobody needs them.
- The pool stays while something that is not the installation's is in it.
- The gateway keeps its policy, with both ways into the lab closed. Remove its VM by hand.
- The files on the controller stay: the installation file, the records, the image catalog and the secret store.
- To install again later, declare the next revision of each image: a release's name is never used twice.

## When a change of the platform stops

`adlab install`, `upgrade` and `uninstall` write down each phase. If one fails or is interrupted, `adlab doctor`
reports it, and `deploy`, `reset`, `next` and `vpn export` refuse until it is settled:

```text
error: adlab install stopped in images: run `adlab install` again, which goes on from what is there
```

Run the same command again. It looks at the host and plans only the rest. If an image cannot be built for now,
declare the template you had before in the installation file, and `adlab install` ends without the build.

## When a run does not fit

`deploy`, `reset` and `next` measure each node first, and create or destroy nothing if the run has no room:

```text
failed: pve01: not enough memory now: the run needs 8704 MiB and the node can give 7409, 1295 MiB short
```

Stop what else uses the node, or choose a smaller family. `adlab plan` answers the same question at any time
("Room now"). What each family takes is in [capacity](../capacity.md), and the rule in
[ADR-0033](../adr/0033-a-run-is-admitted-against-what-is-free-now.md).

## Switch to the next exercise

```bash
adlab next --mode guided                      # the first untrained family of the catalog
adlab next --mode blind                       # one drawn among the untrained, without its name
adlab next --mode blind --destroy <run-id>    # also when the active run is not FINISHED
```

It never destroys a run that is not FINISHED unless you name it, and it chooses the next family, and
checks that it fits, before destroying anything
([ADR-0032](../adr/0032-next-draws-from-the-untrained-families.md)).

## An engagement, from the first access to its end

```bash
adlab vpn export <run-id> --public-key KEY > wg-adlab.conf   # opens the run and starts the window
adlab status                                                 # the time left
adlab finish <run-id>                                        # ends it now
```

- The first export starts the family's window (2 h 30 for AD-01) and writes the contract, `engagement.md`, in the run's
  directory: give it to the student with the configuration. Another key does not move the end.
- The end is a systemd timer on the controller, `adlab-finish-<run-id>.timer`. If it cannot be set, no access opens.
  If the controller was off when the window closed, the run is finished as soon as it is back; until then the student
  may still be in, and the lab is as closed to everything else as ever.
- `FINISHED` means that the gateway has confirmed that the student is out. Only
  [the fix](#the-fix-and-its-retest) reopens it.
- `adlab vpn revoke` only shuts the student out for now: the window goes on, and a new export lets them in again.

The contract is the briefing of the run, in every mode: the questions, what may be touched, the limits, how the report is
graded and what is kept. `--mode` changes what it tells and never the lab
([ADR-0049](../adr/0049-one-table-says-what-each-mode-tells.md)):

| Mode | What changes |
|---|---|
| `guided` | the contract also says what the exercise is about, and what to read |
| `standard` | nothing else |
| `blind` | no command names the family |
| `exam` | as `blind`; the report is due 24 hours after the end, and only the first one counts |
| `red_team` | the business objectives and the operational discipline come first |
| `purple_team` | not open yet: it needs the telemetry of AD-30 |

In Blind and Exam modes the contract does not say what the exercise is about, and a variant you do not choose is drawn
among the family's exercises. No command tells you which
([ADR-0045](../adr/0045-an-engagement-ends-by-itself.md)).

## The report, and what the run says about it

```bash
cp docs/templates/report.md report.md      # the student fills it in, from the first minute
adlab finish <run-id>                      # if the window has not closed yet
adlab report <run-id> report.md            # before the run is destroyed; --json for scripts
adlab report <run-id> --export kept        # a copy of what the contract lets you keep
```

The comments of the template explain each field. The command refuses a report that leaves a question without an answer,
says "not proven" without the attempts, or holds a password, a hash, a ticket or a key. It then asks the run, and prints
one fact per line:

| Fact | PASS means |
|---|---|
| `identifiers` | the references the report cites are those of this run's documents |
| `access` | the audit log shows who read those documents within the window |
| `inventory` | every entry of the asset register exists. `WARN`: a machine of the scope is not in it |
| `objects` | the machines and objects of the findings exist |
| `false positives` | no finding is about a legitimate object that only looks wrong |
| `complete` | always: it counts what the report holds |
| `scope register` | the machines and networks the report names are the contract's |
| `scope` | the firewall blocked nothing from the student outside the run's networks |
| `services` | what the company uses still works |
| `time` | always: the minutes used, and those the window had |

- The facts are not a score. The command exits with `0` when the comparison went well, whatever it says.
- `UNKNOWN` means that nobody could tell: a machine that is off, or a gateway without
  [the call that counts what it blocked](../../networking/opnsense/README.md#the-engines-api-user).
  `adlab logs <run-id> report` says why. Hand the report in again once it is solved.
- The report and `facts.json` stay after `adlab destroy`. A new report replaces both, except in Exam mode.
- `--export` writes the contract, the report, the facts and their digests in a new directory, also after
  `adlab destroy`. `export.json` has the last day the contract lets you keep them; deleting them then is up to you.

## The fix, and its retest

```bash
adlab remediate <run-id> --public-key '<key>' > wg-adlab.conf   # after the report; 45 minutes
adlab retest <run-id>                                          # --json for scripts
adlab destroy <run-id>
```

`remediate` tries the containment boundary again before it opens anything, which takes a few minutes. It prints the
password of `adm-assessor`, an administrator of the run's domain that exists only for this. If the boundary leaks, the
run is quarantined.

`retest` shuts the student out, deletes that account and checks two things: that the exposure is gone, and that what the
company uses still works. If one of them fails and there is time left, `adlab remediate` opens the run again: the end
does not move.

- `UNKNOWN` can also mean that the account is still there with a new password: only a person can say if it is a good one.
- The verdict goes to `facts.json`, and the report cannot be handed in again.
- When the 45 minutes are over the access closes by itself, and `retest` still works.

## The review, if you want one

```bash
adlab review <run-id>          # after the report, also once the run was destroyed; --json for scripts
```

A language model reads the report and gives its opinion: points for each dimension with a passage of the report, and what
to do better. It is advice, and nothing else needs it. The [anchors](../evaluation.md#ai-assisted-review-adr-0022) are
public, and the facts limit the points: a report that cites no document of the run gets none for Objectives. The result
stays in `review.json`, and another review replaces it.

Choose the model in `installation.yaml`:

| Provider | What it needs | Where the report goes |
|---|---|---|
| `claude` | an API key made only for this: `printf '%s\n' "$key" \| adlab-secrets set ADLAB_REVIEWER_KEY` | to Anthropic, which bills each review; `claude-opus-5-6` needs an account that lets it keep the data for 30 days |
| `ollama` | an [Ollama](https://ollama.com/) server with the model already pulled, and memory for a long text | nowhere, if the server is yours and the model's name does not end in `cloud` |

```yaml
reviewer:
  provider: claude
  model: claude-opus-5-6
```

If the report leaves your network, the command names who gets it and asks first; `--yes` answers for a script. It sends the
contract, the report, the facts, the theme and whether there was a weakness, and never a password or the seed.

### Present it to the client

```bash
adlab debrief <run-id>         # 15 minutes with a model that plays the client
```

The same model plays the contact that the contract names, who has read your report and knows no technical terms. Write as
many lines as you need: an empty line sends them, and an empty line at once ends the conversation. Your 15 minutes stop
while the model is writing. Nobody grades it, and the conversation stays in `debrief.md`.

A hosted model asks for your consent in the same way, and gets what you say too. Every answer sends the report again, so a
debrief costs about as much as one review per answer.

## When a deployment stops

1. `adlab status` names the step that stopped, says why, and gives the commands that can follow.
2. `adlab logs <run-id>` lists the logs, the last one written at the end. `adlab logs <run-id> <phase>`
   shows one. Passwords were masked when it was written.
3. Then choose:

| What you see | Do |
|---|---|
| `FAILED`, and the cause is outside the run: a host that did not answer, a full disk, a playbook you have fixed | `adlab deploy --resume <run-id>`: it goes on from the last finished phase and judges every gate again |
| `FAILED`, and the run itself is wrong: a VM changed by hand, another variant or revision wanted | `adlab destroy <run-id>`, or `adlab reset <run-id>` to deploy the same exercise again |
| `FAILED` while it was being destroyed | `adlab destroy <run-id>` again |
| `QUARANTINED` | close the way out of the lab that the gate found, then `adlab destroy <run-id>`: a quarantined run is never resumed |

In the blind and exam modes, `adlab status` says only which step stopped, by its number. The logs name
the family's phases and machines, so `adlab logs` asks for `--reveal`.

## Tell somebody else what is wrong

An error ends with its code, like `code: error.run-locked`. A code stays the same when the message changes, so it is what
to search for, and what to cite in an issue.

```bash
adlab diagnostics show            # the environment and the current run; --json for programs
adlab diagnostics show <run-id>
```

It says what `adlab doctor` and `adlab status` say, with what each finding means and what can be done. Passwords, keys and
tokens are left out, and names and addresses become pseudonyms (`node-1`, `address-3f9a01bc`), the same in every answer of
your installation ([ADR-0055](../adr/0055-a-diagnostic-has-a-code-and-leaves-clean.md)). Read it before you send it: a
filter does not know every secret. Nothing is sent by itself.

In the blind and exam modes it names no phase, no check and no reason.

For an issue, take the whole as one file:

```bash
adlab diagnostics export          # shows every line, asks, and writes adlab-diagnostics.json
```

It has the versions, the profile, the last operation with its code and phase, and the same diagnostics. A file that
exists is not replaced. Attach it yourself, if you agree with every line.

An AI client can ask for the same by itself, if you let it: [the assistant](./assistant.md).

## What stays of a run

```bash
adlab runs                # every run: ready after how long, lasted how long, ended how
adlab status <run-id>     # one of them, also after it was destroyed
```

| In the run's directory | While the run exists | After `adlab destroy` |
|---|---|---|
| `run.json`, `events.jsonl`: the record | readable by root | kept |
| `gates.json`, `logs/`: the evidence, with the secrets masked | readable by root | kept |
| `engagement.md`: the contract, once somebody was let in | readable by root | kept |
| `report.md`, `facts.json`: the report, and what the run says about it | readable by root | kept |
| `review.json`: what the reviewer says about it, if one was asked | readable by root | kept |
| `debrief.md`: what you and the simulated client said, if you met | readable by root | kept |
| `instructor.age`: what a report is compared with | encrypted with the instructor's key | kept |
| `confidential.age`: Terraform's state, the definition, the inventory and the passwords | encrypted; open only while an operation uses it | deleted |

`adlab doctor` warns when confidential files are readable. If no operation is under way, one was killed: resume the
run or destroy it, and they are sealed or deleted. For runs that were destroyed by an older version, run
`adlab upgrade`. A directory without `run.json` was made by hand with `run.sh`, and adlab leaves it alone.

To look inside, or to run Terraform by hand, unpack the archive in the run's directory and delete it, so that there
are not two versions of the state. The next operation seals the files again:

```bash
cd ~/.local/share/adlab/runs/<run-id>
(umask 077 && adlab-secrets unseal < confidential.age | tar x) && rm confidential.age
```

Without the age identity nobody can open it, and adlab cannot destroy the run ([backups](./backups.md),
[ADR-0044](../adr/0044-a-runs-confidential-files-are-sealed-at-rest.md)).
