# Ansible — configuration layer

Ansible converges systems: network/DNS, time sync, domain controller install, domain join,
applications, synthetic business data, and validation. Playbooks are composed **by phase** and
reflect service dependencies; reusable **roles** represent services and capabilities (AD DS,
DNS, members, files, apps, PKI, database, telemetry, users, test data).

- Idempotent tasks are distinguished from one-time instance-creation operations.
- The inventory is **derived from provisioning outputs** (not hand-maintained for secrets).
- Reference collections: [`microsoft.ad`], [`ansible.windows`] and `community.general`, pinned in
  `collections/requirements.yml`. The OPNsense gateway is not configured by Ansible (ADR-0023).

> After release, Ansible must not undo legitimate changes the student made during the exercise.

## How a run is configured

`adlab deploy` runs `playbooks/bootstrap.yml` and then one playbook per phase, in the order of the
`phases` of the family's `family.yaml`: phase `common` is `playbooks/common.yml`, which applies the
role `common`. It passes the run's inventory, its secrets and `adlab_variant`. Each phase logs to
`logs/<phase>.log` in the run's directory, with the secrets masked, and is a checkpoint that
`adlab deploy --resume RUN_ID` continues from
([ADR-0026](../docs/adr/0026-deployment-checkpoints-and-host-takeover.md)).

`bootstrap.yml` takes each host over from cloudbase-init: it waits for the first boot to finish and
gives the Administrator a password that was never on the configuration drive. The engine then
removes that drive.

## Running one playbook by hand

Every run needs its admin path: open the admin path on OPNsense
(`php /root/admin-path.php on`, [networking/wireguard](../networking/wireguard/README.md)): the
lab answers the controller only while it is on. Then, on the controller, for a run that
`adlab deploy` made:

```bash
ansible/run-playbook.sh lab-local-01-0001 playbooks/ping.yml
ansible/run-playbook.sh lab-local-01-0001 playbooks/scenario_ad01.yml -e adlab_variant=hardened
```

A run made without the engine (`terraform/README.md`) needs its inventory and identities first:

```bash
cd /root/ad-cyber-range
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
terraform/stacks/run/run.sh inventory lab-local-01-ad01-0001
ansible/run-playbook.sh lab-local-01-ad01-0001 playbooks/ping.yml
ansible/run-playbook.sh lab-local-01-ad01-0001 playbooks/common.yml
.venv/bin/adlab identities scenarios/AD-01-cerberus/manifest.yaml --out ~/.local/share/adlab/runs/lab-local-01-ad01-0001
ansible/run-playbook.sh lab-local-01-ad01-0001 playbooks/site.yml   # every phase
```

The confidential files of a run that `adlab deploy` made are sealed: unpack them first
([how](../docs/guides/command-line.md)). The next operation on the run seals them again.

Close the path afterwards (`php /root/admin-path.php off`, which also kills the controller's
open states). `adlab deploy` does both itself.

Either way the run's directory (`~/.local/share/adlab/runs/<run_id>/`, owner-only) holds:

- **`inventory.yml`**, from the compiled run or from `terraform output -json`. Hosts are grouped by OS family (`windows`,
  `linux`), which carries the connection settings, and by role (`dc`, `app`, `workstation`, ...).
  It holds no secret: each Windows host's `ansible_password` is a reference to
  `adlab_admin_passwords['<host>']`, written in that host's block and keyed by its own name.
  The reference must not go through `inventory_hostname`: under `delegate_to` Ansible keeps the
  original host's `inventory_hostname` when it templates the delegated host's connection, so such
  a reference connects to the delegated host with the original host's password (a task delegated
  from `app01` to `dc01` was UNREACHABLE for that reason; `tests/unit/test_run_inventory_script.py`).
- **`secrets/`** (0700, files 0600): the values, each marked `!unsafe` so Ansible never templates
  it, passed with `-e @<file>`. Never run a playbook with `-vvv`, which prints connection variables.

  | File | Holds |
  |---|---|
  | `credentials.yml` | from the state's sensitive outputs: the first password of each VM, which `bootstrap.yml` replaces, and the DSRM password |
  | `admin-passwords.yml` | each host's Administrator password, `adlab_admin_passwords`; `adlab deploy` draws it once |
  | `identity-passwords.yml` | the synthetic users' passwords |
  | `target-artifact.yml` | the identifier each host's target artifact carries; `adlab deploy` draws them |
  | `domain-managed.yml` | no secret: the members whose Administrator password Windows LAPS manages, which the run reaches as the domain's Administrator ([ADR-0031](../docs/adr/0031-a-member-under-laps-is-administered-by-the-domain.md)) |
  | `help-desk/`, `scan/` | AD-03: the passwords of the technicians' administrative accounts and of the printer's |

  A run made by hand has no `admin-passwords.yml`: its hosts keep their first passwords, and
  `credentials.yml` defines `adlab_admin_passwords` with them.

Windows hosts are reached over **WinRM on HTTPS (5986) with NTLM**, as the local Administrator,
through the WireGuard admin peer. Certificate validation is off on this path only: each VM's
listener has a self-signed certificate made by cloudbase-init, and the tunnel and ADMIN_PATH
contain the risk ([ADR-0002](../docs/adr/0002-ansible-for-configuration.md)).

## Playbooks and roles

| Playbook | Hosts | Does |
|---|---|---|
| `playbooks/ping.yml` | `windows` | `ansible.windows.win_ping` over WinRM |
| `playbooks/bootstrap.yml` | `windows` | replaces the first Administrator password once cloudbase-init is done; only `adlab deploy` runs it |
| `playbooks/common.yml` | `windows` | the `common` role |
| `playbooks/ad_ds.yml` | `dc[0]` | the `ad_ds` role: the run's first domain controller |
| `playbooks/synthetic_identities.yml` | `dc[0]` | the `synthetic_identities` role |
| `playbooks/domain_member.yml` | `windows:!dc` | the `domain_member` role |
| `playbooks/site.yml` | phases | 1 `common.yml`, 2 `ad_ds.yml`, 3 `synthetic_identities.yml`, 4 `domain_member.yml` |
| `playbooks/check-dc.yml` | `dc[0]` | read-only health checks (a preview of gate G3): dcdiag, time, DNS |

**`roles/common`**: the baseline every Windows host gets before its own role.

| Task | Setting |
|---|---|
| Time zone | `common_time_zone`, `UTC` |
| Time source | `NtpServer` = the segment's gateway (`.1`, OPNsense, stratum 2) with flag `0x8`, `Type` = `NTP`; W32Time automatic (`tasks/time.yml`, which `ad_ds` applies again). Members keep the gateway after they join: switching them to the domain hierarchy would need `common` to know who is a member, or each run would undo the other |
| Windows Update | automatic updates off (`NoAutoUpdate` policy): the lab has no Internet |
| Windows Firewall | on in every profile, and the `WinRM HTTPS` rule open in every profile (cloudbase-init limits it to Public, which a domain join leaves) |
| First-run setup of Windows 11 | on a workstation, ended by one automatic logon of the Administrator at the console, and a restart (`tasks/first_logon.yml`). Until somebody logs on there, Windows keeps the scheduled tasks of every account but SYSTEM in a queue. The password is in the registry only during that restart |

On day 20 it ran twice against AD-01 (`dc01`, `app01`, `ws01`). The first run made 4–5 changes
per host; the second made none (`changed=0`). Afterwards every host was in UTC, synchronized
from its own gateway at stratum 3, with automatic updates off and all three firewall profiles on.

**`roles/ad_ds`**: the run's first domain controller.

| Step | How |
|---|---|
| Forest name | `adlab_domain`: the run's domain, derived from the scenario's seed under `.test` (`adlab.engine.naming`; AD-01's seed 82914 gives `polaris.test`), NetBIOS name its first label in capitals |
| DSRM password | `adlab_dsrm_password`: a random password per run in the run's state, passed through `secrets/credentials.yml` |
| Promotion | the AD DS role (`win_feature`), then `microsoft.ad.domain` with DNS, which reboots the host itself |
| Readiness | polls (40 × 15 s at most) until `Get-ADDomain`, the SYSVOL and NETLOGON shares and the DC's `_ldap._tcp.dc._msdcs` SRV record all answer; never a fixed sleep |
| Time | `common`'s time tasks again: the promotion resets `NtpServer` and `Type`, so without them the second run would not be clean |
| DNS | no forwarders and no recursion (the lab has no Internet: a lookup outside the run's zones fails at once), and an AD-integrated reverse zone per segment the run uses (secure dynamic updates) |

On day 21, against AD-01, the first run of `site.yml` took 13–14 minutes, the promotion and its
reboot included. The second took about 75 seconds and changed nothing on any host. `check-dc.yml`
found:

- dcdiag with no critical failure. A fresh forest always fails the two event-log tests: DFS
  Replication warns while SYSVOL is first shared, and the System log holds Netlogon's 5516 (once,
  while the machine SID becomes the domain SID) and cloudbase-init stopped by the reboot. Every
  clone's SID was checked unique, so 5516 is not a cloning problem;
- the clock synchronized from 10.29.30.1;
- no forwarders, recursion off, reverse zones `10.29.10`, `20.29.10` and `30.29.10.in-addr.arpa`,
  and the SRV record pointing at `dc01.polaris.test`.

**`roles/domain_member`**: points DNS at the run's domain controllers, joins the domain with
`microsoft.ad.membership` (as the first DC's Administrator, whose password is that VM's own in
`adlab_admin_passwords`) and reboots, then polls `Test-ComputerSecureChannel` until the channel is up. A join
resets the time service like a promotion does, so the role applies `common`'s time tasks again.
Ansible keeps reaching the member as its local Administrator, over the WinRM rule `common` opened
in every firewall profile: cloudbase-init opens it for the Public profile only, and a joined
host's network is in the Domain profile.

**`roles/synthetic_identities`**: the run's fictitious organization, from `identities.json`.
`adlab identities MANIFEST --out RUN_DIR` writes that file from the scenario's seed
(`adlab.engine.identities`). People, departments and job titles come from the project's own
lists, and the same seed always gives the same people. In `secrets/`
goes `identity-passwords.yml` (owner-only): one random password per user, per run, independent of the
seed, created once and kept on reruns. The role creates:

- an OU named after the company (`OU=Polaris`) and an OU per department under it;
- a global security group per department (`SG-FIN`, `SG-HR`, `SG-IT`, `SG-OPS`, `SG-SALES`,
  `SG-LEGAL`);
- each user in their department's OU, with title, department and company, in the department's
  group. The password is set only on creation (`update_password: on_create`);
- a final check that the company OU holds exactly `identity.user_count` users.

On day 24, AD-01's seed gave 25 people in six departments (FIN 3, HR 3, IT 6, LEGAL 4, OPS 3,
SALES 6), each in their OU and group with title, department and company. `app01` and `ws01`
joined `polaris.test`. A full `site.yml` took about 18 minutes, and the second run changed nothing
on any host. Two earlier cycles found the two fixes above: the WinRM rule's profile, and the time
settings a join resets.

## AD-01 Cerberus (plan day 26)

After the baseline (the phases of `site.yml`), AD-01 has a phase, a playbook and a role for each of:

| Role | Host | Does |
|---|---|---|
| `service_accounts` | `dc[0]` | a KDS root key and a group managed service account (gMSA) for the application: the honest, well-managed baseline |
| `app_iis` | `app` | IIS on Server Core with a small internal site; the application pool runs as the gMSA (no password) with an HTTP SPN; only domain users get in, by integrated authentication |
| `target_artifact` | `app` | a fictitious contracts register stamped with an identifier of its own, with object-access auditing (SACL) on |
| `background_activity` | `dc[0]`, `app`, `ws01` | shared devices that log on, open files on the `Common` share and use the intranet ([ADR-0048](../docs/adr/0048-the-company-moves-without-reaching-the-exercise.md)) |
| `scenario_ad01` | `app` | AD-01's exercise variants, committed in the role: `default` (a legacy service account with a human password, the deliberate weakness) and `hardened` (the default; the gMSA baseline stands) |

The reusable roles are **secure by default**: an SPN on a gMSA is normal. Only the `scenario_ad01`
role applies the risk condition, and it does so only in its `default` variant (`-e
adlab_variant=default`); the `hardened` variant is the default, so a checkout alone configures
the safe lab. The condition is public (ADR-0025); the legacy account's password is not: the
variant draws it per run and records it in the run's directory. An operator may still hide a
condition for a course by overriding a variant from `ADLAB_PRIVATE_DIR`, as
`ansible/roles/scenario_ad01/README.md` describes.

`playbooks/gate_ad01.yml` checks the result for gates G4 and G5 and changes nothing
([ADR-0030](../docs/adr/0030-a-family-checks-its-own-exercise.md)).

## AD-03 Echo (plan day 42)

After the same baseline, AD-03 has these phases:

| Role | Host | Does |
|---|---|---|
| `local_administration` | `dc[0]` | a separate administrative account (`adm-*`) for the technician of each kind of computer, the groups `ADM-Servers` and `ADM-Workstations`, an OU for each kind, and its two policies: one puts the group in the computers' `Administrators`, the other turns Windows LAPS on |
| `laps_member` | `windows:!dc` | makes each member process the policies, and waits until its password is one that LAPS generated and the directory holds |
| `target_artifact` | the two servers | one register on each, for one department: `files01` has the clients' letters (`SG-OPS`), `ledger01` the firm's books (`SG-FIN`) |
| `background_activity` | `dc[0]`, `files01`, `ws01` | the same shared devices as in AD-01; this family has no intranet |
| `scenario_ad03` | `windows:!dc` | the accounts that look alike, and the variant. Only `hardened` exists; the maintainer writes `default` ([its README](./roles/scenario_ad03/README.md)) |

LAPS makes the password the run drew for each member worthless, so from `local_administration` on the
run logs on to the members as the domain's Administrator
([ADR-0031](../docs/adr/0031-a-member-under-laps-is-administered-by-the-domain.md)).

`playbooks/gate_ad03.yml` checks the result for gates G4 and G5: each department reads its document and
another one is refused, each technician administers the computers they look after, and each member has
the administrators its variant says and a managed password.

Both variants were accepted on the lab on day 43
([record](../docs/acceptance/2026-12-29-ad03-both-variants.md)).

## AD-04 Archive (plan day 70)

After the same baseline, AD-04 has these phases:

| Role | Host | Does |
|---|---|---|
| `file_server` | `dc[0]`, `files01` | one plan of access for the documents of every department: a domain local group for each right on each folder (`FS-Sales-Read`, `FS-Sales-Change`), whose members are departments; folders that inherit nothing from the volume and shares, both naming those groups and nobody else; and fictitious documents about the run's own people |
| `target_artifact` | `files01` | the clients' tax returns, in the folder `Returns` of that plan, for Finance |
| `background_activity` | `dc[0]`, `files01`, `ws01` | the same shared devices as in AD-01; this family has no intranet |
| `scenario_ad04` | `files01` | the folders that only look open, and the variant ([its README](./roles/scenario_ad04/README.md)) |

`file_server` is for any family that needs a file server kept as it should be. Its `defaults/main.yml` has the
folders and documents that every company keeps, one folder for each department, and under
`file_server_businesses` what the business of one company adds: the role of the family's file server
(`document_server`, `tenancy_server`) chooses it. The questions that a gate asks a file server are there too
(`tasks/ways.yml` and `tasks/requests.yml`).

`playbooks/gate_ad04.yml` checks the result for gates G4 and G5 by asking for the documents: somebody of
each department, and the assessor, try to open every document and to create a file in every folder, by
every share that leads there, the administrative ones too. Only the requests to the network are made in
their names (`runas` with `logon_type=new_credentials`), so nobody logs on at the workstation.

Both variants were accepted on the lab on day 70, and a second pass of these four phases changed nothing
([record](../docs/acceptance/2027-01-01-ad04-both-variants.md)). The gate was also tried against stand-ins with one fault at a time.

## AD-05 Sentinel (plan day 73)

After the same baseline, AD-05 has these phases:

| Role | Host | Does |
|---|---|---|
| `account_lifecycle` | `dc[0]`, and the auditing on every host | the units `Temporary`, `Services` and `Departed`; the domain's password and lockout rules, written in the Default Domain Policy; a stricter policy for the group `SG-PROGRAMS`; the accounts that the seasons leave behind, each disabled, with an end or with an owner; and the records of logons, failures included |
| `service_accounts` | `dc[0]` | the same managed account as in AD-01, for the roster's web server |
| `app_iis` | `app01` | the crew roster: who is at work, in which function and until when |
| `target_artifact` | `app01` | the crew records, in the share `CrewRecords`, for Operations |
| `background_activity` | `dc[0]`, `app01`, `ws01` | the same shared devices as in AD-01, which look at the roster |
| `scenario_ad05` | `dc[0]` | the variant. Only `hardened` exists; the maintainer writes `default` ([its README](./roles/scenario_ad05/README.md)) |

`account_lifecycle` is for any family that needs more accounts than its staff. The accounts come from the
run's seed (`life_cycle` in `identities.json`), and what to change of the rules is in its
`defaults/main.yml`. It writes them in the policy and not only in the domain's attributes, because the
domain controller copies the first over the second at every refresh.

`playbooks/gate_ad05.yml` checks the result for gates G4 and G5 by logging on: every account of the life
cycle, somebody of each department and the assessor ask for the roster and for a crew record, in the same
way as in AD-04, and the answer is compared with the plan, the reason of a refusal included. An account
made for the purpose tries the password and lockout rules, and is deleted.

**These roles have not run on the lab yet.** They were tried twice in a row against stand-ins for the
Windows modules and cmdlets, and the gate and the retest against a directory with one fault at a time.

## AD-06 Locksmith (plan day 77)

After the same baseline, AD-06 has these phases:

| Role | Host | Does |
|---|---|---|
| `file_server` | `dc[0]`, `files01` | the same plan of access as in AD-04, with the documents of a housing association |
| `delegation` | `dc[0]` | the unit `Administration`, with second accounts for two technicians and for one administrator; the group `SG-HELPDESK`; the entries that a plan gives each group, for one class of object and in the places it looks after; and the records of every change |
| `target_artifact` | `files01` | the tenancy agreements, in the folder `Tenancies`, for Legal |
| `background_activity` | `dc[0]`, `files01`, `ws01` | the same shared devices as in AD-01; this family has no intranet |
| `scenario_ad06` | `dc[0]` | what only looks wrong, and the variant. Only `hardened` exists; the maintainer writes `default` ([its README](./roles/scenario_ad06/README.md)) |

`delegation` is for any family that gives somebody work in the directory. `delegation_plan` is a table like the
one a client should have: the group, its work, the rights, the class of object, the places, who agreed and until
when. Another role writes rows of its own with `tasks_from: entries`. The accounts come from the run's seed
(`administration` in `identities.json`).

`playbooks/gate_ad06.yml` checks the result for gates G4 and G5. The domain controller says, to somebody of each
department, to both technicians and to the assessor, what they may change of every object
([ADR-0053](../docs/adr/0053-the-directory-says-what-an-account-may-change.md)), and the answers are compared with
the plan. A technician also does the agreed work, and tries what is not their work, on an account that the gate
makes in each unit and deletes. The departments open their documents as in AD-04.

**These roles have not run on the lab yet.** They were tried twice in a row against stand-ins for the
Windows modules and cmdlets, and the gate and the retest against a directory with one fault at a time.

## AD-02 Ghost (plan day 80)

After the same baseline, AD-02 has these phases:

| Role | Host | Does |
|---|---|---|
| `program_accounts` | `dc[0]` | the unit `Services`, with an account for the nightly copy and one for the plotter station, each with its owner, its purpose and a random password that does not expire; the group `SG-PROGRAMS`; and the records of every ticket and every change of an account |
| `file_server` | `dc[0]`, `files01` | the same plan of access as in AD-04, with the documents of a firm of surveyors. The nightly copy reads each department's folder, and the plotter station the folder `Plots` |
| `program_work` | `files01`, `ws01` | a scheduled task for each program, under its account: a copy every night, and the plotter's queue every 18 minutes |
| `target_artifact` | `files01` | the filed surveys, in the folder `Surveys`, for Operations |
| `background_activity` | `dc[0]`, `files01`, `ws01` | the same shared devices as in AD-01; this family has no intranet |
| `scenario_ad02` | `dc[0]` | the exceptions that are in order, and the variant. Only `hardened` exists; the maintainer writes `default` ([its README](./roles/scenario_ad02/README.md)) |

`program_accounts` and `program_work` are for any family whose company has programs of its own. Who they are comes from
the run's seed (`programs` in `identities.json`), and what each does is a command in `program_work_plan`. The tasks are
made and tried once by `background_activity` (`stations.yml`, `once.yml`), as for a shared device.

`playbooks/gate_ad02.yml` checks the result for gates G4 and G5. It asks the domain controller for a ticket without a
proof in the name of every account and computer, runs the task of each program, and opens the documents as in AD-04.

**These roles have not run on the lab yet.** They were tried twice in a row against stand-ins for the
Windows modules and cmdlets, and the gate and the retest against a directory with one fault at a time. The request
for a ticket was also tried against a real Kerberos server (MIT).

## AD-07 Legacy (plan day 85)

After the same baseline, AD-07 has these phases:

| Role | Host | Does |
|---|---|---|
| `legacy_service` | `app01` | the round planner, its test copy and two other programs of the cooperative, each a Windows service behind a wrapper: its files in `Program Files`, its data apart, its settings in a key of their own, a virtual account with the rights it needs, the list of who may do what with it, and the records of every change |
| `remote_desktop` | `app01` | an ordinary session for the staff of Operations and for the assessor ([ADR-0052](../docs/adr/0052-a-local-question-starts-with-a-session.md)) |
| `target_artifact` | `app01` | the payments to the farms, in the share `MilkPayments`, for Finance |
| `background_activity` | `dc[0]`, `app01`, `ws01` | the same shared devices as in AD-01; this family has no intranet |
| `scenario_ad07` | `app01` | the variant. Only `hardened` exists; the maintainer writes `default` ([its README](./roles/scenario_ad07/README.md)) |

`legacy_service_plan` says what each service is, like the table a client should have. The programs are small scripts
that do invented work every two minutes, so that a gate can see whether they still do it. The wrapper is WinSW, which
the controller downloads once, by its digest ([ADR-0054](../docs/adr/0054-a-third-party-program-comes-once-by-its-digest.md)).

`playbooks/gate_ad07.yml` checks the result for gates G4 and G5. It lists what decides the program of each service
(the service's own list, its files with every folder above them, its keys), and somebody of each department and the
assessor ask Windows for each right over each of them, logged on at the server. An opened handle is closed again, so
nothing changes. Somebody of Operations reads the plans, and the workstation asks for the price of the day and for a
session.

**These roles have not run on the lab yet.** They were tried twice in a row against stand-ins for the Windows modules
and cmdlets, which ran the programs themselves, and the gate and the retest against a server with one fault at a time.

## Linting

`ansible-lint` (production profile, strict) runs from the repository root, where
`ansible/ansible.cfg` is not read. CI first installs `collections/requirements.yml` and sets
`ANSIBLE_ROLES_PATH=ansible/roles`; `make lint` sets the same roles path.

[`microsoft.ad`]: https://docs.ansible.com/ansible/latest/collections/microsoft/ad/index.html
[`ansible.windows`]: https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html
