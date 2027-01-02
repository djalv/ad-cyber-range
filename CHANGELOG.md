# Changelog

All notable changes to this project are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project
uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **A failed operation says whether it may be tried again** (plan day 106): `retry` in `adlab diagnostics show` is a
  rule of the engine, and a client of the assistant has nothing to guess. `get_summary` closes a conversation with the
  state, what passed, what is pending and the next step
  ([ADR-0060](./docs/adr/0060-the-engine-says-whether-to-try-again.md)).
- `adlab diagnostics export` shows the bundle of an issue, asks, and writes it to a file. Nothing is sent.
- `error.credentials`: Proxmox or the gateway refuses the engine's account. It was `error.provider` before.
- **An AI client can ask for a deployment, and only a person can allow it** (plan day 105): with
  `adlab assistant setup --allow-requests` the client gets `request_operation`, which starts nothing. `adlab approve`
  shows the plan at the terminal, and a yes deploys exactly that plan, once. Another plan, a late answer, a blocked plan
  and a run over the limit are refused
  ([ADR-0059](./docs/adr/0059-a-client-asks-and-a-person-at-the-terminal-allows.md)).
- **The assistant is off until somebody turns it on** (plan day 104): `adlab assistant setup` says what a hosted model
  would get, asks, and gives the client its configuration, without a key or a token in it. `adlab assistant status`
  shows who may ask and who asked last. `adlab assistant disable` takes the consent back at once, also from a client
  that is connected ([ADR-0058](./docs/adr/0058-the-assistants-consent-is-a-file-every-request-looks-for.md)). `adlab wizard`
  offers it as an optional last question.
- `scripts/adlab-assistant.sh` starts the server for a client and loads the environment by itself; the student's server
  gets no secret of the operator.
- `recommend_profile` says in `limited_by` whether the free memory or the installation file decided.
- **The assistant gets from free memory to a plan** (plan day 103): `recommend_profile`, `validate_configuration`,
  `create_plan`, `get_plan`, `get_remediation_options` and `get_student_briefing`. A plan has an id, what it would
  change, its cost, its risks and what blocks it now. It is stored nowhere and approves nothing
  ([ADR-0057](./docs/adr/0057-a-plan-is-made-again-and-not-stored.md)).
- `adlab assistant serve --student` offers a student's assistant the briefing of the run, and nothing else.
- **`adlab assistant serve`** (plan day 101): a local MCP server that an AI client starts, with six questions about what
  the platform supports and what is wrong. It changes nothing, refuses what is not in its contract, and its answers are
  sanitized ([guide](./docs/guides/assistant.md),
  [ADR-0056](./docs/adr/0056-the-assistants-server-is-a-table-of-questions.md)). It needs the new optional extra
  `assistant`, which is the official MCP SDK.
- **`adlab diagnostics show`** (plan day 100): what is wrong with the environment and the run, with what it means and what
  can be done, and without what must not leave the controller. Secrets are left out, and names and addresses become
  pseudonyms ([ADR-0055](./docs/adr/0055-a-diagnostic-has-a-code-and-leaves-clean.md)). `schemas/` has the contract of a
  diagnostic and of an operation, for the assistant to come.
- Every check, gate and error has a stable code. Commands print it after an error, `adlab doctor --json` has it in
  `checks[]`, and `adlab status --json` in `steps[]`.
- **AD-07 Legacy's lab, without its exercise** (plan day 85): the reusable roles `legacy_service` (old programs that run as
  services behind a wrapper, each with a place, an identity and lists of its own, and the records of every change) and
  `remote_desktop` (an ordinary session for the people who are named), the payments to the farms as the target, the gate
  and the retest. Both ask Windows, as somebody of each department at the server, for each right that would let them
  decide what a service runs. Only the `hardened` variant exists, and it was not deployed yet.
- The wrapper of those services is WinSW (MIT license). The controller downloads it once, by its digest
  ([ADR-0054](./docs/adr/0054-a-third-party-program-comes-once-by-its-digest.md)).
- `adlab report` recognizes the name of a service, and of the files beside its program, as something that exists.
- **AD-02 Ghost's lab, without its exercise** (plan day 80): the reusable roles `program_accounts` (an account for each
  program, with its owner, its purpose and a random password, and the records of tickets) and `program_work` (what each
  program does by itself), the filed surveys as the target, the gate and the retest. Both ask the domain controller for
  a ticket without a proof in the name of every account, and compare the answers with the plan. Only the `hardened`
  variant exists, and it was not deployed yet.
- Every run's seed now also gives two programs that are older than the domain, with an owner each. Only AD-02 creates
  their accounts.
- `file_server` can name a program in the plan of a folder, and `background_activity` can run a command of another role
  instead of opening a document. The gate of AD-02 runs the same tasks once more.
- **AD-06 Locksmith's lab, without its exercise** (plan day 77): the reusable role `delegation` (a plan of who does which
  work in the directory, the entries that it needs and no others, second accounts for the help desk and the administrator
  in a unit of their own, and the records of every change), the tenancy agreements as the target, the gate and the
  retest. Both ask the domain controller what each account may change and compare the answer with the plan (ADR-0053).
  Only the `hardened` variant exists, and it was not deployed yet.
- Every run's seed now also gives the second accounts of two technicians and one administrator. Only AD-06 creates them.
- `file_server` keeps the documents of more than one kind of company: what the business adds is chosen by the role of the
  family's file server. Its questions (`ways.yml`, `requests.yml`) moved there from `scenario_ad04`, which asks as before.
- **AD-05 Sentinel's lab, without its exercise** (plan day 73): the reusable role `account_lifecycle` (a place for every
  account that is not the staff's, an owner or an end for each, the domain's password and lockout policy, a stricter one
  for the accounts that run programs, and the records of failed logons), the crew roster on `app01`, the crew records as
  the target, the gate and the retest. Both log on as every one of these accounts and compare Windows' reason with the
  plan. Only the `hardened` variant exists, and it was not deployed yet.
- Every run's seed now also gives the accounts that a life cycle leaves behind: people who left, people who come for a
  season, somebody on leave, two accounts that run programs and one for emergencies. Only AD-05 creates them.
- Study text *Stored Credentials and Data Protection* for AD-08 Vault (`docs/learn/`, plan day 93), written before its lab:
  what a profile holds, where Windows and its programs keep credentials, how the Data Protection API protects them and
  for whom, what the domain can recover, what Credential Guard isolates and what it does not, why an entry is exposed as
  far as its profile, and how less is stored without making anybody wait.
- AD-08's public design: `family.yaml` (a domain controller, a file server and two workstations, 12 GB, which needs the
  second node), the manifest, the briefing and the engagement contract with its four questions. The student starts with
  an ordinary session at the counter, and their own prepared profile is the subject. Until a run can span two nodes
  (ADR-0024), `adlab plan` refuses this family for lack of RAM.
- Study text *Windows Services and Local Privilege* for AD-07 Legacy (`docs/learn/`, plan day 84), written before its lab: the
  Service Control Manager, the identities and tokens of services, what a process hands on to its children, who may change a
  service, its files and its settings, where a local weakness ends, how an old program gathers rights, the records that a
  change leaves and the ones it does not, and how services are corrected without losing a night's work.
- AD-07's public design: `family.yaml` (a domain controller, a server with the company's programs and a workstation, 8 GB),
  the manifest, the briefing and the engagement contract with its four questions. The student starts with an ordinary
  Remote Desktop session on that server ([ADR-0052](./docs/adr/0052-a-local-question-starts-with-a-session.md)) and may
  change one test copy of a service, which they restore. The lab is not written yet, so `adlab deploy` refuses it.
- Study text *Pre-Authentication in Kerberos* for AD-02 Ghost (`docs/learn/`, plan day 79), written before its lab: the first
  exchange message by message, how a password becomes a key, what the proof proves and what it does not, why accounts are
  excused from it, what a missing proof exposes, the records it leaves, how exceptions are reviewed, and how they end
  without stopping the programs that still need them.
- AD-02's public design: `family.yaml` (a domain controller, a file server and a workstation, 8 GB), the manifest, the
  briefing and the engagement contract with its four questions. The lab is not written yet, so `adlab deploy` refuses it.
- Study text *Directory Permissions and Delegated Administration* for AD-06 Locksmith (`docs/learn/`, plan day 76), written
  before its lab: the descriptor of a directory object, rights down to one attribute or one operation, inheritance between
  units, protected accounts, what a right over an object is worth, the design of a delegation, how it outgrows its job, how
  rights are reviewed, and how they are taken back without stopping the help desk.
- AD-06's public design: `family.yaml` (a domain controller, a file server and a workstation, 8 GB), the manifest, the
  briefing and the engagement contract with its four questions. It allows the student one change, written down before and
  undone. The lab is not written yet, so `adlab deploy` refuses it.
- Study text *Account Lifecycle and Password Policy* for AD-05 Sentinel (`docs/learn/`, plan day 72), written before its
  lab: who tells the directory that somebody left, the states of an account and what each one stops, what the last-logon
  attributes can prove, which password and lockout rules reach an account, what lockout does not prevent, the review of
  accounts, and how to close them without stopping anybody's work.
- AD-05's public design: `family.yaml` (a domain controller, an internal web server with the crew roster and a
  workstation, 8.5 GB), the manifest, the briefing and the engagement contract with its four questions.
- **AD-04 Archive's lab and its exercise** (plan day 70): the reusable role `file_server` (one plan of access, a group for
  each right on each folder, folders and shares that name those groups, and documents from the seed), two folders that
  only look open, the gate and the retest. Both open every document and write in every folder as somebody of each
  department, by every share that leads there. The `hardened` variant is the default; the `default` variant leaves a
  legacy share and a direct folder right on `Returns` for `SG-EXTERNAL` from an old external audit. Both reached READY on
  the lab; nobody has solved it yet.
- Study text *File Services and Authorization* for AD-04 Archive (`docs/learn/`, plan day 69), written before its lab: shares,
  NTFS permissions and inheritance, effective access, groups for roles and rights, how access drifts, access reviews,
  the records of a file server, and how to correct a permission without stopping anybody's work.
- AD-04's public design: `family.yaml` (a domain controller, a file server and a workstation, 8 GB), the manifest, the
  briefing and the engagement contract with its four questions.
- **`adlab debrief` lets the student present the report to a simulated client** (plan day 68, ADR-0051): for 15 minutes the
  reviewer's model plays the contact of the contract, who knows the report and the facts and not the answer key. Nobody
  grades it, and the conversation stays in the run's `debrief.md`. It was not tried with a real model yet.
- `docs/acceptance/review-calibration.md`: how to compare the reviewer with reports graded by hand. Nobody did it yet.
- **`adlab review` asks a language model for its opinion on a report** (plan day 66, ADR-0050), once the engagement is over:
  points per dimension of a published rubric, with a passage of the report and suggestions. It is optional and it is advice.
  The facts limit the points, whatever the report tells the model. The model is Anthropic's API or an Ollama server of
  yours, chosen in `installation.yaml`; a hosted one gets nothing before you accept. Nobody has compared its points with
  reports graded by hand yet.
- **The six training modes** (plan day 65, ADR-0049): one table says what each tells, and every command reads it. Guided gives
  the theme and what to read; in Exam the report is due 24 hours after the end and the first one counts; Red Team puts the
  business objectives and the operational discipline first; Purple Team waits for AD-30. The contract of a run now has
  the limits on logons, how the report is graded and what is kept.
- `adlab report` also compares the scope register and the asset register, which are now sections of
  `docs/templates/report.md`. **A report made from the older template is refused.**
- `adlab report <run-id> --export <directory>` copies the contract, the report and the facts out of the installation, with
  the last day they may be kept.
- **The company moves while the student works** (plan day 64, ADR-0048): three shared devices log on, open files on a
  `Common` share and use the intranet at times drawn from the seed, one or two disabled accounts were never deleted, and the
  files look like nobody tidies them. No other virtual machine is needed, and `adlab report` never takes the devices for
  the student.
- **`adlab remediate` and `adlab retest`** (plan day 63, ADR-0047): after an accepted report, the student comes back for
  45 minutes with an administrative account that expires by itself, applies the fix they recommended, and the lab says
  whether the exposure is gone and the services still work (EG-06). The containment boundary is tried again before the
  access reopens.
- **`adlab report` compares a student's report with the run** (plan day 62, ADR-0046): whether the cited identifiers are
  the run's, who read the documents within the window, whether the objects exist, false positives, attempts outside
  the scope, and whether the services still work. The student starts from `docs/templates/report.md`, and the facts go to
  `facts.json`. They are not a score. **On the gateway, install `StudentController.php` again with `api-access.php`**
  (`networking/opnsense/README.md`); until then the scope is UNKNOWN.
- **An engagement has a contract and an end** (plan day 61, ADR-0045). `adlab vpn export` writes the run's contract with
  its machines, networks and deadline, and sets a timer that ends the window even if the controller was off then.
  `adlab finish` ends it by hand. In Blind and Exam modes the contract does not name the theme, and the variant is
  drawn without being told; `adlab deploy` and `adlab next` still use `hardened` in the others. **On the controller,
  install `scripts/adlab-secrets.sh` again.**
- An [emergency runbook](docs/runbooks/emergency.md): how to close the lab with Proxmox and OPNsense alone (plan day
  58; not rehearsed yet), and [the state of M1's acceptance](docs/acceptance/M1.md).
- What is confidential in a run's directory (Terraform's state, the definition, the inventory, the passwords) is one
  encrypted file whenever no operation uses it (plan day 57, ADR-0044). **On the controller, install
  `scripts/adlab-secrets.sh` again before the next `deploy`**, which refuses to start without it, and run
  `adlab upgrade`: it deletes what older versions left of destroyed runs.
- `adlab runs` lists every run: how long it took to be ready, how long it lasted and how it ended.
- `adlab status` also shows how long each step took and what stopped it, the images and tools the run was built
  with, and all the resources it ever owned. The run record is now in its third version.
- `adlab doctor` warns when a run's confidential files are readable.
- `adlab upgrade` brings an installation to the version of the code, from one plan: it keeps an encrypted backup,
  migrates the files an older version wrote, and does what `adlab install` would (plan day 56, ADR-0043). **Run it
  after every update of the controller.** Install `scripts/adlab-secrets.sh` there again first: a backup is now
  called `NAME.age`, and the caller chooses the extension before it.
- `adlab uninstall` removes from the host only what carries the installation's mark and the templates that its
  catalog recorded, and says why everything else stays. It asks for the installation's name.
- `install`, `upgrade` and `uninstall` write down each phase. While one is unfinished, `adlab doctor` fails and
  nobody is let into the lab. The same command finishes it from what is on the host.
- `adlab wizard` describes, plans and approves an installation in nine steps, in the terminal (plan day 55,
  ADR-0042). It writes the same file and makes the same plan as `adlab init` and `adlab install`. What this version
  does not support is on the list with its status and cannot be chosen. It needs the `tui` extra, now pinned to
  Textual 8.2.8.
- `adlab init` also looks at the gateway's API, as its sixth step.
- `adlab install` builds the images that the installation file declares and the host lacks (plan day 54,
  ADR-0041): it compares the media with their digests, asks for the license terms, runs Packer, checks the
  template for secrets and records it in the installation's image catalog. Templates that already exist are
  adopted. **After updating the controller, run `adlab install` once:** until the templates are recorded,
  `adlab doctor` fails and no run starts.
- `adlab images list` shows each release, when its evaluation ends and which families use its image.
  `adlab images remove` destroys one that nothing needs.
- `deploy`, `reset` and `next` refuse a template that is missing, altered, expired or not recorded, the
  containment probe's included, before they create or destroy anything. `adlab doctor` says the same, and warns
  21 days before an evaluation ends.
- Windows builds run `check-secrets.ps1` right before sysprep. The releases that exist were built without it.
- `packer/images.yaml` defines the images, and `packer/BUILDS.md` is generated from `packer/builds/` by
  `make builds`.
- The CRTE track (ADR-0038): families AD-33 to AD-42 in the catalog, all planned, and a new level `crte`. The
  plan gains 43 tasks, numbered after the last one so that no open issue changes its number, and v1.0.0 moves to
  2027-03-15. `docs/crte-track.md` maps each learning objective to the families that practise it.
- Specification v1.3: section 6.5 with the track, and chapter 16 on lean labs, a cheap cloud, the controlled
  egress, the lab's Entra ID tenant and Defender for Endpoint. New gate G2g and criteria C-02, C-03 and HY-01 to
  HY-04.
- ADR-0040 (proposed): a third node, the i7-4790 desktop with 16 GB, and three votes for pve01. Plan days 370 to
  372, before the capacity decision. With it, only AD-31 and AD-32 do not fit at home on paper.
- ADR-0037: home first, and EC2 Spot instances for what does not fit, within US$ 20 a month for every cloud bill.
  ADR-0039 (proposed): the only way out of the lab, for the two families that need Microsoft's services.
- `adlab gateway` makes the gateway converge to its policy, from an approved plan and with the lab closed until
  the result has been read back (plan day 52, ADR-0036). It takes an encrypted backup first, never corrects an
  object that is not the installation's, and `--restore` undoes a change that stopped half-way. While one is
  unfinished, `adlab deploy` and `adlab vpn export` refuse. It replaces `policy.php` and `wireguard.php`.
- `adlab-secrets backup NAME` keeps an encrypted copy of a configuration in the store. **Install
  `scripts/adlab-secrets.sh` on the controller again** before the first `adlab gateway`.
- The student starts with an ordinary domain account, `assessor`, which the client creates for the assessment
  (ADR-0035). It is in no department and not in `Domain Users`. `adlab vpn export` hands it over on standard
  error, next to the configuration; gate G3 checks that it logs on and has no other group.
- AD-03 Echo's lab, in its `hardened` variant (plan day 42): separate administrative accounts for the help
  desk, a policy that places its groups on the computers they look after, Windows LAPS on every member, an
  audited document on each server and `gate_ad03.yml`.
- AD-03 Echo's `default` variant (issue #42): the contractor's local `support` account is an administrator of
  both servers with one human-chosen password for the two, drawn per run and kept in the run's `secrets/`;
  the remote restriction on local accounts is lifted there, and the servers' objects say what the installer's
  sheet left. The workstation has none of it. G5 checks the condition on each member, and `family.yaml`
  lists the variant.
- The run reaches a member under Windows LAPS as the domain's Administrator (ADR-0031), so it can still
  be resumed and judged.
- A new OPNsense gateway comes up from the official image with no default credential and nothing typed by
  hand (plan day 51): `scripts/opnsense-image.sh` verifies the image, `networking/opnsense/build_media.py`
  makes a CD with new credentials, `first_boot.py` has it imported, and `terraform/stacks/gateway` holds the VM.
- `adlab install` prepares a Proxmox host from an approved plan (plan day 50, ADR-0034): pool, roles, users,
  tokens, permissions and build storage. `--plan` only shows it, `--approve PLAN_ID` is refused if the host
  changed since. It never deletes, adopts what was made by hand, and a second run changes nothing.
- `scripts/lab-bridge.sh` creates the lab's bridge on the host behind a rollback timer.
- `scripts/adlab-secrets.sh`, the controller's secret store, is now in the repository.
- `adlab init` looks at the Proxmox host and at the controller before it asks, and offers what it found as the
  default answers (plan day 49): version, nodes, CPU, memory, storages, bridges, pools, the newest release of
  each image, address conflicts, DNS, clocks and tools. It only reads, and what it did not find has no default.
- `adlab doctor` checks the controller's tools and their versions.
- A run is admitted against the memory and storage each node has free **now** (plan day 48, ADR-0033), and
  the refusal names the node, the resource and the amount. What a run holds is in its record until it is
  destroyed. `resources.storage_policy` sets how much each disk may grow and what must stay free.
  **`adlab deploy` now needs the `Sys.Audit` grant** of `docs/guides/proxmox-automation-account.md`.
- `adlab doctor` checks the platform, not only the software (plan day 47): the Proxmox API and its
  certificate, the token's rights, each node's memory, storage and templates, the gateway's API, the
  controller's tunnel and its routes. It changes nothing. What nobody can tell is `UNKNOWN`, which makes the
  platform not ready.
- `adlab init` writes the installation file from questions, or from a file with `--config`. It validates
  it, never quotes a value in an error, keeps the file it replaces and refuses while a run is active.
- `adlab next` (plan day 45, ADR-0032): destroys the finished run and deploys a family nobody has trained
  here, drawn at random in the modes that hide it. It never destroys an unfinished run it was not given.
- `adlab logs RUN [PHASE]`, and an `adlab status` that shows the student's access, the time left, why a
  run stopped and the commands that can follow.
- `adlab catalog` tells which families fit this installation.
- `--json` on every command that only reads. Exit codes, keys and the way out of a failure are in the new
  guide `docs/guides/command-line.md`.
- Gates G4 and G5 (plan day 40, ADR-0030), and with them the state READY: `adlab deploy` now ends with a
  run that can be opened to its student. Each family checks its own exercise with a playbook
  (`gate_ad01.yml`); the engine checks that the briefing and the contract hold no secret and describe
  this run. Each server's target artifact carries an identifier of its own, drawn for the run.
- `adlab vpn export RUN_ID --public-key KEY` and `adlab vpn revoke RUN_ID` (plan day 38, ADR-0029).
  Access opens only on a run whose gates passed, and only to its own segments. Revoking it cuts the
  open connections and checks that nothing is left. The student's private key never reaches the engine.
- `adlab deploy` opens and closes ADMIN_PATH itself, through the OPNsense API. **The gateway needs the
  new policy and the engine's API user**: see `networking/opnsense/README.md`.
- `scripts/restore-test.sh` (plan day 46) proves that the newest backup of the store can be restored: it
  decrypts every copy in memory and compares the newest ones with the live files.
- Study text *Local Administration in a Domain* for AD-03 Echo (`docs/learn/`, plan day 41), written
  before the lab: local accounts and groups, logon types, tokens and UAC, remote administration, why a
  shared credential removes the boundary between hosts, Windows LAPS, separate administrative accounts,
  the events that show it all, and a remediation that keeps the help desk working.
- AD-03's public design: `family.yaml` (a domain controller, two member servers and a workstation, 10 GB
  in all) and the engagement contract.
- `make textbook` builds every study text. Each has a `book.yaml` with its cover and its PDF's name.
- Gate G2, containment (plan day 37, ADR-0028). `adlab deploy` clones a small Linux probe on each
  segment before the run's first VM exists, and one more with the other gates. Its packets expire at the
  gateway, which answers only for what its policy lets through, so nothing is scanned and nothing
  leaves the lab. An open way quarantines the run and powers it off.
- The installation file declares `network.protected`, the machines no run may reach, and each node's
  `probe_template`. **Both are required**: add them to an existing file.
- Gates G0, G1 and G3 (plan day 36). `adlab deploy` judges them once the run is configured: the
  scenario's files, the pinned versions and the capacity; the VMs, their hardware and their networks;
  DNS, clocks, dcdiag, membership and the run's users. `adlab status` shows each verdict and its
  evidence, recorded in `gates.json`. A gate that fails, or whose facts cannot be collected, fails
  the run, and `adlab deploy --resume` judges them all again.
- `adlab destroy` and `adlab reset` (plan day 35, ADR-0027). `destroy` deletes what is in the run's
  Terraform state, after checking that each VM still carries the run's tag, then looks for anything
  left. A leftover is reported, never deleted, and keeps the run FAILED. The run's secrets go with
  it; its record and logs stay. `reset` deploys the same scenario, seed and variant as a new run.
- `adlab deploy` (plan day 34, ADR-0026): it provisions a run with Terraform and configures it with
  one playbook per phase, up to VALIDATING. It takes `--revision`, `--mode`, `--seed` (random unless
  given; never shown in the blind and exam modes), `--placement` and `--variant`. Each phase has its
  own log with the secrets masked, and is a checkpoint: after a failure,
  `adlab deploy --resume RUN_ID` continues from the last one.
- `playbooks/bootstrap.yml`: right after the first boot each Windows host gets an Administrator
  password that never travelled through cloud-init, and the engine removes the cloud-init drive.
  Any local user could read the first password from that drive.
- Scenario compiler and `adlab plan` (plan day 33): a manifest, its `family.yaml` and the
  installation file become one deterministic run, with its VMs, addresses, networks, templates, RAM
  per node, disk and estimated time. A run that does not fit says how much RAM is missing (exit
  1). `--out DIR` writes `run.auto.tfvars.json` and `inventory.yml`, and never replaces a run's.
- `schemas/family.schema.json`: `adlab validate`, CI and pre-commit now check every `family.yaml`.
- `schemas/installation.example.yaml`, and `resources.nodes` in the installation schema: each
  node's RAM, reserved RAM and templates. `adlab plan` reads it from
  `~/.config/adlab/installation.yaml` or `ADLAB_INSTALLATION_FILE`.
- Run registry (`src/adlab/engine/runs.py`, plan day 31): each run's record (`run.json`: state,
  phase history, owner-only, replaced atomically) and event log (`events.jsonl`) live in the
  directory `run.sh` already uses. An installation-wide lock refuses a second operation, and a
  new run is refused until the previous one is destroyed. `adlab status` reads the real record;
  it never shows the seed, and hides the family in the blind and exam modes.
- Study text *Active Directory Fundamentals* for AD-01 Cerberus (`docs/learn/`): a textbook-style
  PDF that teaches directories, Kerberos, SPNs, service accounts and gMSAs, and the exposure of
  poorly managed service identities, with no solution to the exercise. Its Markdown sources are
  built by `make textbook` (`tools/textbook/`, headless Chromium); the `tools` extra now pins
  markdown and pypdf.
- Daily plan for the whole specification: 283 tasks, 2026-12-03 to 2027-03-04, up to v1.0.0. New: the
  installer with its TUI, the MCP assistant (M1-A/B), several targets, AD-09 to AD-32, the AWS
  backend, telemetry and Purple Team, Tailscale and Headscale, concurrent runs and the stable
  release. Each family is a study text with its public design, then the lab, then the blind
  engagement; three approved variants per family follow each level.
- The planning workbook's "Spec coverage" sheet: every section, gate, criterion, command and family
  of the specification with the tasks that deliver it, checked against the specification's sources.
- Repository scaffolding for milestone **M0 — Foundation**: the `adlab` CLI skeleton with the
  command surface from the specification, the scenario and installation JSON Schemas, Pydantic
  manifest models, the 32-family catalog index with the AD-01 (Cerberus) and AD-03 (Echo)
  example manifests, reference OPNsense/WireGuard configuration, reference Terraform modules
  and Packer templates, ADRs 0001–0018, and the architecture, gates, evaluation and roadmap
  docs.
- DevOps foundation: CI, IaC and schema workflows, pre-commit, Dependabot, issue and PR
  templates, CODEOWNERS, SECURITY, CONTRIBUTING and Code of Conduct.
- `AGENTS.md`, `CLAUDE.md` and Copilot instructions describing the project for AI tools.
- ADR-0021 (engagement mode: a client contract per run, an explicit end, evidence the lab can
  verify, a retest of the student's fix) and ADR-0022 (advisory AI reviewer after the
  engagement).
- Command stubs `adlab finish`, `adlab retest` and `adlab review`.
- Technical specification (chapter 15 included) and the day-by-day plan (`docs/planning/`).
- Engineering standards (`docs/engineering/coding-standards.md`) and the "How to write code"
  section in `AGENTS.md`, for people and AI agents alike.
- Application service layer (`adlab.service`) and the `adlab validate` command.
- A strict quality gate in CI: an explicit, broad ruff rule set (Google docstrings, naming,
  complexity, security), `mypy --strict`, architecture contracts (import-linter), a 90%
  coverage floor, ansible-lint with the production profile, ShellCheck and PSScriptAnalyzer.
- `scripts/host-inventory.sh`: a read-only report that checks a candidate Proxmox host against
  the Basic profile (virtualization, IOMMU, RAM, disk, wired NIC, UEFI) without printing serial
  numbers, MAC or IP addresses.
- `tools/`: the generators of the planning workbook, the plan's labels, milestones, issues and
  GitHub Project, and the specification PDF, with tests and `make plan`, `make plan-sync` and
  `make spec`. Their output is unchanged by the move (cell-by-cell and page-by-page checks).
- `.github/rulesets/protect-main.json`: the main-branch ruleset, versioned.
- CI job `gitleaks (secret scan)`, a required check that scans the whole history of every pull
  request, since GitHub secret scanning is not available for this private repository; Dependabot
  alerts and security updates are enabled.
- CONTRIBUTING describes the daily routine of the build plan.
- ADR-0020 (the lab addressing plan): 10.29.<VLAN>.0/24 per segment and the 10.220.0.0/24
  WireGuard tunnel.
- `docs/guides/proxmox-host.md`: how the lab host was hardened on day 5 (key-only SSH, the
  datacenter firewall, rollback timers for remote changes) and the tested versions in the
  support matrix (Proxmox VE 9.3.1, kernel 7.0.14-30-pve).
- `docs/network-plan.md`: the lab's networks as built on day 6: `vmbr1` with no host address
  (not even IPv6 link-local), the controller LXC 200 at .240, Proxmox ID ranges, firewalls and
  the overlap check.
- `docs/guides/proxmox-automation-account.md`: the day 7 automation accounts. `adlab@pve`
  (Terraform) and `packer@pve` (Packer) have no password, roles only on `/pool/adlab`,
  `local-lvm`, `vmbr1` and (Packer) the ISO storage, and privilege-separated tokens that
  expire on 2027-06-30, kept in an age-encrypted store on the controller; 13 positive and
  negative API tests. The controller's toolchain versions are in the support matrix.
- `networking/opnsense/README.md` and `bootstrap.php`: the containment gateway as built on day 8
  (VM 201, OPNsense 26.1.6, WAN 192.168.1.241, lab VLANs 10/20/30 at .1, management on the WAN
  only, keys-only SSH, IPv6 off) and the traps met: the installer's default LAN collides with
  the home router, the install needs 3 GB, and `reply-to` breaks management from the WAN subnet.
- `networking/opnsense/policy.php`: the lab's default-deny policy, applied on day 9 and
  idempotent. Aliases, a `LAB` interface group and eight rules let the lab reach only itself and
  the gateway's ping and NTP. Outbound NAT is manual with no rules, there is no DNS or DHCP on
  the gateway, and IPv6 is blocked. `policy.reference.md` documents each rule.
- `docs/acceptance/`: gate evidence for the permanent infrastructure. The first record is G2 for
  that policy: 5 positive and 25 negative tests from two diskless Alpine probes (VMs 208 and 209,
  driven over their serial consoles), with zero packets leaked in three captures on the host.
- WireGuard on day 10: `networking/opnsense/wireguard.php` builds the instance `adlab` (UDP
  51820, 10.220.0.1/24) and the peers `admin-controller` (.2, the controller's `wg-adlab`, up at
  boot) and `student` (.10). Each side generates its own keys. The tunnel rules in `policy.php`
  let the student reach `RUN_SCOPE`. The controller reaches SSH, WinRM and ping only through
  ADMIN_PATH, which is off by default; `admin-path.php` toggles it and kills open states when
  closing. `networking/wireguard/README.md` describes the build. The N-01 record has 11 positive
  and 38 negative tests, with a throwaway client that routed everything into the tunnel; it
  includes a spoofed admin address and an open session cut by ADMIN_PATH.
- Weekly review 2 (day 11):
  - G2 rerun after the week's changes: 5 positive and 28 negative tests passed;
  - ADR-0023: the gateway's base is applied by scripts on the gateway and per-run changes go
    through its REST API, not the Ansible collection that ADR-0007 named. This supersedes
    specification §13.4;
  - dated "as built" updates to ADRs 0005, 0007, 0008, 0011 and 0012;
  - `docs/guides/backups.md`: what is backed up, where and how, with the host's configuration
    now encrypted in the controller's store and the store copied out of the container.
- `packer/windows-server/`: the first real image build (day 13), Windows Server 2022 Standard
  Core from the evaluation ISO. It uses the `proxmox-iso` builder (plugin pinned at 1.2.4) with
  UEFI and Secure Boot, `q35` and VirtIO SCSI. A generated CD carries `autounattend.xml` and a
  first-logon script that installs the VirtIO drivers and the guest agent, turns IPv6 off and
  opens WinRM over HTTPS to the controller only. Builds run on `vmbr0`, never on the lab bridge.
  The Packer token gained that bridge and a dedicated storage, `adlab-build`, where it can delete
  the CD that carries the build password. A probe from another host on the build network found
  WinRM over HTTP briefly open by Windows' default. It now stays closed from the first DHCP lease
  on, because the network driver installs only after the first-logon script has closed the port.
- WS2022 Core template `r001` (day 14), built in two stages:
  - `base` (template 9000) installs the 2026-11 cumulative update from Microsoft's catalog (Windows
    Update offered nothing newer than 2023-11), pinned and signature-checked, then what Windows
    Update offers on top;
  - `release` (template 9001) clones the base, installs cloudbase-init 1.1.9 (pinned and
    signature-checked) and runs sysprep with cloudbase-init's answer file. Clones get their host
    name, static address, Administrator password and an HTTPS WinRM listener from Proxmox's
    configdrive2;
  - the build password never survives into a clone: a clone without `cipassword` stays locked
    (tested);
  - native Windows LAPS is present;
  - `packer/BUILDS.md` records the release and how it was verified.

  The configdrive holds the password in clear text, so the deploy engine (plan day 34) must delete
  the drive, power-cycle the VM and rotate the password.
- Windows 11 Enterprise workstation template `r001` (day 15), `packer/windows-client/`:
  - the same two-stage pipeline as the server, its scripts and cloudbase-init configuration now
    shared in `packer/windows-common/`;
  - vTPM 2.0, Secure Boot, 4 GB and a 64 GB thin disk; Windows 11's CPU check bypassed in WinPE,
    because the host's CPU is not on its list;
  - the built-in Administrator as the local account;
  - device encryption, consumer features and Store updates off before any network, and per-user
    app packages removed before sysprep;
  - clones keep the build's online activation (`SkipRearm`). A rearmed evaluation clone has no
    grace period, and the lab has no Internet; rebuild before the 90 days end (`packer/BUILDS.md`);
  - the host name is set after OOBE, by `SetupComplete.cmd`, because OOBE renames a Windows client
    after the specialize pass.

- Linux probe template `tpl-probe-debian-r001` (day 16), built by `scripts/build-probe-template.sh`
  from Debian 13's genericcloud image, pinned by SHA-512. It holds only harmless test tools (curl,
  netcat, dig, ping, traceroute) and the guest agent, with 512 MB, and clones are set never to
  upgrade without Internet. The support matrix lists the three image templates with their
  activation limits. The M0 exit check is in `docs/roadmap.md`; day 12 moved to M1.
- Terraform `vm` module on `bpg/proxmox` 0.124.0 (day 17), the first real resource:
  - a linked clone of a release template in the `adlab` pool, with fixed CPU and RAM (no
    ballooning), the system disk and one NIC on `vmbr1` in a lab VLAN;
  - cloud-init for the address, gateway `.1`, DNS, a `.test` search domain, the host name and an
    optional sensitive password: a config drive for Windows, NoCloud for Linux;
  - tags `adlab`, `run-<id>` and `role-<role>`; the guest agent on, without Terraform waiting for
    it;
  - validations that keep the address in its VLAN's /24 and refuse base templates,
    infrastructure VM IDs, DNS outside the lab and the host's search domain. `terraform test`
    checks them in CI against a mocked provider;
  - `stacks/example-single` deploys one probe as the smoke test and commits the lock file. It was
    applied and destroyed on the host: right tags, no changes on a second plan, nothing left.

  Release templates now keep their NIC on `vmbr1` with the link down
  (`scripts/template-nic-to-lab.sh`), because the Terraform token may not use `vmbr0`.
- The AD-01 Cerberus family's public, secure-by-default infrastructure (day 26),
  `scenarios/AD-01-cerberus/` and new roles:
  - `family.yaml` (topology, segments, phases, variants) and `engagement.yaml` (the client
    contract: context, questions, scope, window, prohibited actions; ADR-0021);
  - `service_accounts` (a KDS root key, a gMSA for the application and its HTTP SPN, on the DC);
  - `app_iis` (an internal IIS site on Server Core whose application pool runs as the gMSA);
  - `target_artifact` (a fictitious contracts register with a per-run identifier, on an
    access-controlled SMB share outside the web root, with object-access auditing / SACL on);
  - `scenario_ad01`, the seam that loads the exercise variant from the operator's private
    manifest outside the repository; it ships no risk condition and defaults to the hardened
    (safe) outcome. `playbooks/ad-01.yml` runs the family in order.

  The whole family converges idempotently (a second run changes nothing) and the site answers
  over HTTP under the gMSA. The deliberate weakness, its per-run secret and the answer key stay
  out of the repository and any PR (AGENTS.md, spec §5/§8.1).

- A timed full cycle (day 25), `scripts/timed-cycle.sh`. It provisions a run from scratch, runs
  every Ansible phase, reruns `site.yml` (which must change nothing), checks the DC and destroys
  the run, timing each phase. AD-01 went from nothing to a ready domain in 27 minutes, with the
  promotion taking 12 and the workstation's first boot 6.6; a whole cycle takes 32 minutes. The
  timings are in `docs/capacity.md` for `adlab plan`'s estimates.
- Domain members and a synthetic organization (day 24):
  - `adlab.engine.identities` derives a run's fictitious people, departments and job titles from
    the scenario's seed, using the project's own name lists. The hidden engine step
    `adlab identities` writes `identities.json` and an owner-only file of random per-run
    passwords, which survive reruns;
  - the `synthetic_identities` role creates an OU per department, a security group each, and the
    users (password set only on creation), then checks the count against the manifest;
  - the `domain_member` role points DNS at the domain controllers, joins with a reboot and polls
    the secure channel;
  - `common` opens WinRM over HTTPS in every firewall profile (cloudbase-init limits it to
    Public, which a join leaves), and both promotion and join re-apply the time settings they
    reset.

- The run's first domain controller (day 21):
  - the forest is named from the scenario's seed under `.test` (`adlab.engine.naming`; AD-01's
    seed gives `polaris.test`);
  - its DSRM password is one more random password in the run's state;
  - the `ad_ds` role installs AD DS, creates the forest with `microsoft.ad.domain` (which reboots
    the host), and polls until the directory, SYSVOL and the DC's SRV records answer. It puts the
    time settings the promotion resets back, removes DNS forwarders, turns recursion off and adds
    a reverse zone per segment;
  - `check-dc.yml` (a preview of gate G3) checks dcdiag, the time source and DNS.

  Against AD-01, the first run took 13–14 minutes. The second changed nothing, and dcdiag
  reported no critical failure: only the two event-log tests a fresh forest always fails.
- Ansible reaches a run (day 20):
  - `run.sh inventory` writes the run's `inventory.yml` from the Terraform outputs, grouped by OS
    family and role, with no secret in it. It also writes an owner-only `credentials.yml` with
    one bootstrap password per VM, each marked `!unsafe`. `ansible/run-playbook.sh` runs a
    playbook with both files;
  - WinRM over HTTPS with NTLM through the admin peer. Certificate validation is off on this lab
    path only, recorded in ADR-0002;
  - `ping.yml`, `common.yml`, and the `common` role: UTC, NTP from the segment's gateway,
    automatic Windows Update off, Windows Firewall on.

  Against AD-01, `win_ping` answered on all three VMs. A second run of `common` changed nothing,
  and every host was synchronized from its gateway. CI installs the collections before
  ansible-lint, and `ansible.cfg` also searches the controller's collections.
- Per-run Terraform stack (day 19), `terraform/stacks/run/`:
  - a run is a JSON definition (`examples/ad-01.tfvars.json` is AD-01 by hand) turned into VMs by
    the `vm` module, with one random bootstrap password per VM kept only in the run's state;
  - `run.sh` gives every run its own directory under `~/.local/share/adlab/runs/<run_id>/`
    (definition, state, saved plan and provider data, owner-only), and drives each change as a
    saved plan, a summary from `terraform show -json`, then the apply of that plan;
  - CI validates the stack and tests it against mocked providers.

  AD-01 came up through it in 9 seconds and went down in 5, leaving nothing in the pool.
- Capacity measurements (day 18), in `docs/capacity.md`. A domain controller (a throwaway forest),
  a member and a Windows 11 workstation were cloned by the `vm` module and measured on the host
  and in the guests. Each Windows VM is resident for its whole allocation, so the RAM budget's
  arithmetic is the real cost. AD-03 holds with its members at 2 GB, AD-08 stays undecided until
  the second node is measured, and KSM, forced on, saved about 1 GiB. ADR-0019 has a dated update, and the RAM budget
  sheet carries the measured values. The week's backups were taken (gateway, host configuration,
  store).
- ADR-0024 (proposed): a second Proxmox node, a laptop with 8 GB, for capacity only. It joins
  `pve01` in a cluster where `pve01` keeps quorum alone (two of three votes). The lab trunk runs
  on a direct cable between the nodes, with no host address on `vmbr1` on either. Templates are
  copied per node with node-coded IDs (91xx on `pve02`), and the RAM budget is counted per node.

### Changed
- `adlab assistant serve` refuses to start until `adlab assistant setup` was answered with a yes. An installation that
  used the assistant before has to answer once.
- `adlab doctor` and `adlab wizard` refuse a Proxmox VE before version 9, which lacks a right that the engine's role
  needs. Before, the first sign of it was a deployment that stopped.
- A run's record is in version 4: a step that stopped keeps the code of what stopped it. `adlab upgrade` rewrites the
  older ones.
- What `adlab doctor` and the wizard advise comes from one table, next to the meaning of each code.
- The developer guide was followed in a clean clone, and its steps for a new scenario now name everything the contract needs,
  the study text that comes before the lab, and the retest playbook (plan day 67).
- The host guide says [how to turn the host off](docs/guides/proxmox-host.md#turning-the-host-off) (plan day 60): the
  journal of the reference installation showed that its power had been cut at the end of every session since day 5.
- [Getting started](docs/guides/getting-started.md) goes from an empty Proxmox host to the first exercise, and the
  README says what works today (plan day 59). `.env.example` lists only the settings that something reads. A release
  now ships `SHA256SUMS` next to its files.
- `adlab plan` estimates the time up to READY, gates included, from this month's deployments: 35 minutes for
  AD-01 and 38 for AD-03 (plan day 43).
- **The whole installation file is checked, and a choice this version does not support is refused**:
  another provider, topology, VPN, firewall, run network or storage, remote access, Internet egress. They
  were accepted and ignored.
- `adlab doctor` exits with 1 on a machine without an installation file.
- A family that was piloted and released is `validated` in the catalog, no longer `stable`; it can also be
  `awaiting regression` or `retired`, as the specification names them.
- `adlab` writes its error messages to the standard error, and a failure names the command that shows its
  log instead of a path.
- AD-01's intranet site takes only integrated Windows authentication, with the pool's managed account
  decrypting the Kerberos tickets; it used to answer anyone.
- The weekly backup includes the controller's installation file (`docs/guides/backups.md`).
- `ansible/collections/requirements.yml` pins exact versions, which gate G0 compares with the
  installed ones.
- Each configuration phase is one playbook named after it: `identities.yml` is now
  `synthetic_identities.yml`, `domain_members.yml` is `domain_member.yml`, and AD-01's roles have
  their own playbooks in place of `ad-01.yml`. AD-01 joins its members to the domain before it
  creates the service accounts they use.
- A run's passwords live in `secrets/` inside its directory, and the inventory refers to
  `adlab_admin_passwords`.
- Exercise variants are committed in `ansible/roles/scenario_*/tasks/<variant>.yml` (ADR-0025):
  AD-01 ships its `default` variant (a legacy service account with a human password drawn per run
  and never rotated, RC4 permitted, an SPN, no privilege beyond `Domain Users`) and the `hardened`
  no-op, which stays the default. An operator may still hide a condition for a course by
  overriding a variant from `ADLAB_PRIVATE_DIR`. The role's `examples/` templates and their
  `.gitignore` rule are gone; AGENTS.md, the READMEs, `docs/evaluation.md` and the AD-01 briefing
  and `family.yaml` now state the public condition. Per-run secrets stay outside the repository.
- CI pins PSScriptAnalyzer at 1.25.0 and installs it only when missing: reinstalling the runner's
  loaded copy with `-Force` broke the analyzer once on main. The job also retries a script, up to
  three attempts, when the analyzer itself crashes with a NullReferenceException; findings and any
  other error still fail it.
- CI installs the Ansible collections from their official repositories, pinned by commit
  (`ansible/collections/requirements-git.yml`), when Ansible Galaxy is down.
- Daily plan: up to five tasks a day from 2026-12-28, two of them trainings, instead of one. The
  numbers are names now and the dates come from the pace (`PACE`), so another change of pace
  renumbers nothing. There is one review per Sunday; 31 of the planned ones are dropped.
- Daily plan: the open tasks are numbered in order, so days 41 to 81 have new numbers; 1 to 40 keep
  theirs. Milestones are due on their last task (M1 on January 4, 2027, with the installer in it).
  The second node (ADR-0024) is D87–D92, before AD-08, and is done when it arrives.
- The project generator reads and writes boards of more than 100 items, adds weeks and phases
  without losing the items' values, and writes or moves only what changed.
- CI's Packer job also runs `packer validate -syntax-only` on every template; a full validate needs
  the Proxmox endpoint and the build password, which only the controller has.
- All repository content is written in English; the specification (v1.2) and the daily plan
  were rewritten, not just translated.
- The CLI calls only the application service; the domain never prints or reads global paths.
- The catalog is validated by Pydantic models (`Family`, `Catalog`); closed value sets became
  enums.
- Terraform modules follow the standard layout (`main`/`variables`/`outputs`/`versions`), and
  stacks now commit their `.terraform.lock.hcl`.
- Quality tools are pinned to exact versions (ruff, mypy, import-linter, yamllint).
- IaC Validate and Schema Validate run on every push and pull request and end in a gate job
  (`iac-validate gate`, `schema-validate gate`) that branch protection can require; jobs whose
  paths did not change are skipped by `.github/scripts/changed-paths.sh`.
- Daily plan: the controller runs in an unprivileged LXC container on the host's management
  network (created on day 6, tooled on day 7), and the laptop is only the student station, with
  Kali installed natively in dual boot (day 12). The RAM budget counts the container (0.5 GB)
  and starts from the measured host, leaving 10.15 GiB for a scenario (ADR-0019).
- Daily plan: the Downloads sheet records how each medium was verified on day 2 (vendor
  checksum, signature, independent reference or byte-for-byte comparison), and day 4 no longer
  prepares a Proxmox installation stick, since Proxmox was already installed.
- Progress lives on the GitHub Project: `make plan PROGRESS=1` copies each day's Status and
  Actual (h) into the workbook, so its dashboard shows real progress; the weekly review and
  the "How to use" sheet no longer ask for hand edits that regeneration would erase.
- The lab moved from 172.29.x to 10.29.x (ADR-0020): 172.29.0.0/16 lies inside Docker's default
  address pools, so a Docker network on a client could capture the tunnel's traffic. Terraform
  defaults, the reference WireGuard and Ansible examples, the architecture doc and the plan
  follow.

### Fixed
- `adlab diagnostics show RUN` no longer quotes the record of a run when it is broken. In the modes that hide the family,
  the quotation could name it.
- Without Textual, `adlab wizard` names the extra to install; the message had lost its brackets.
- **The shared devices of the background activity never did anything** (plan day 70): Windows 11 keeps the scheduled tasks of
  every account but SYSTEM in a queue until somebody logs on at the console, and in a lab nobody does. The baseline now
  ends that setup with one automatic logon, and a deployment stops if a device does nothing.
- AD-03's gate G4 no longer leaves a document unanswered now and then: two logons at the workstation at once
  could both start the Windows service behind them, and one failed. They now take turns.
- AD-03's gate G4 can read each server's document: Ansible does not give a loop's item to the login of a
  delegated task, so no AD-03 run could reach READY.
- `adlab destroy` says again whether the disks of a run are gone. It looked for them with a permission on
  `/vms/<id>`, and Proxmox deletes that permission together with the VM, so from the second run on it could
  not look. It now reads the result of each VM's destruction, which needs no permission; the role
  `AdlabDiskAudit` is no longer part of `adlab install` (ADR-0027, update).
- A deployment that failed in the blind or exam mode named the phase and the machines, which gives the
  family away. Now only the log does.
- The gateway let the lab send packets to the parts of 10.29.0.0/16 that no segment uses, and those
  left through the WAN towards the home router. `LAB_NETS` now lists the real segments only. Run
  `policy.php` again on the gateway to apply it.
- `service_accounts` created its group in `OU=Polaris`, the company of AD-01's own seed, so a run
  with any other seed failed. The company now comes from the run's `identities.json`.
- Destroying a run left the scenario's own secret (`ad-01-secrets.yml`) in the run's directory, so
  the next run with the same id reused it instead of drawing a new one. `run.sh` now removes every
  `<scenario>-secrets.yml` with the run's other secrets (plan day 32).
- A task delegated from `app01` to `dc01` (AD-01's `default` variant creates its service account
  on the domain controller) was UNREACHABLE: the run inventory defined the Windows hosts'
  `ansible_password` once, as a reference through `inventory_hostname`, and under `delegate_to`
  Ansible keeps the original host's `inventory_hostname`, so the delegated connection was built
  with `app01`'s password. `run.sh inventory` now writes the reference in each host's block,
  keyed by the host's own name; a run needs `run.sh inventory` again before its next playbook.
  Regression test: `tests/unit/test_run_inventory_script.py`.
- `make lint` swallowed yamllint, ansible-lint and terraform failures (`cmd && lint || echo`).
- The CI path detector missed changes, skipping their checks: git quoted unusual file names
  (`"terraform/m\303\263dulo.tf"`), and a rename listed only its destination. It now reads
  NUL-terminated paths with `--no-renames`, with regression tests.

### Removed
- `scripts/lab.sh`, `make lab-up` and `make lab-down`, replaced by `adlab deploy` and
  `adlab destroy`.
- `python -m adlab.validation.manifest_check`, replaced by `adlab validate`.
- `terraform/versions.tf`, which declared providers no module uses.

[Unreleased]: https://github.com/djalv/ad-cyber-range/commits/main
