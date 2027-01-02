# Capacity measurements

Measured RAM, CPU and time on `pve01`, newest first. The budget itself is the "RAM budget" sheet
of the daily plan and [ADR-0019](./adr/0019-basic-profile-16gb.md); this file holds the
measurements behind it, and the timings behind the estimates `adlab plan` reports.
Memory values in MiB unless stated; 1 GiB = 1024 MiB.

## What each family takes

What `adlab deploy` sets aside, and what the node must have free for it: 10% of its memory and 20% of its
storage stay out of reach (ADR-0033). The last two columns are for `pve01`, with 15.5 GiB of memory and a
130 GiB pool.

| Family | VMs | Memory | Disks: set aside / full size | Free memory needed | Free storage needed | Tested |
|---|---|---|---|---|---|---|
| AD-01 | 3 | 8.5 GiB | 27 / 174 GiB | 10.1 GiB | 53.1 GiB | Yes: this is the tested minimum (days 25, 27, 35 and 40) |
| AD-02 | 3 | 8 GiB | 27 / 174 GiB | 9.6 GiB | 53.1 GiB | Not deployed yet (day 80). It asks for as much as AD-04 |
| AD-03 | 4 | 10 GiB | 36 / 214 GiB | 11.6 GiB | 62.1 GiB | Yes, and it is the largest one tested (day 43). It leaves 0.3 GiB of the 11.9 that are free with only the gateway and the controller running |
| AD-04 | 3 | 8 GiB | 27 / 174 GiB | 9.6 GiB | 53.1 GiB | Yes, in both variants (day 70). It asks for less than AD-01 |
| AD-05 | 3 | 8.5 GiB | 27 / 174 GiB | 10.1 GiB | 53.1 GiB | Not deployed yet (day 73). It asks for as much as AD-01 |
| AD-06 | 3 | 8 GiB | 27 / 174 GiB | 9.6 GiB | 53.1 GiB | Not deployed yet (day 77). It asks for as much as AD-04 |
| AD-07 | 3 | 8 GiB | 27 / 164 GiB | 9.6 GiB | 53.1 GiB | Not deployed yet (day 85). It asks for as much memory as AD-04 |

Since plan day 64 every family also has background activity (ADR-0048): three commands on `ws01`, of about a second each,
every 7 to 29 minutes. One turn of one device did not show in the host's memory or load (day 70).

A larger configuration was never tested. The recommended host is the one in
[the support matrix](./support-matrix.md).

## 2027-01-01 — plan day 70: AD-04, the smallest run so far

`adlab deploy AD-04 --variant hardened`, seed 24221977, from nothing to READY without being resumed: every check of
G0 to G5 in PASS. Three VMs (8 GB); nothing else ran on the host but OPNsense and the controller. The host's memory
was read every 30 seconds, and each guest's once the run was READY.

| Phase | Time |
|---|---|
| containment and provisioning | 47 s |
| bootstrap | 10 min 39 s |
| common | 2 min 5 s |
| ad_ds | 12 min 30 s |
| synthetic_identities | 4 min 3 s |
| domain_member | 3 min 11 s |
| file_server | 3 min 1 s |
| target_artifact | 24 s |
| background_activity | 1 min 52 s |
| scenario_ad04 | 32 s |
| gates | 1 min 26 s |
| **total** | **40 min 29 s** |

- **Memory**: the host never had less than 3,411 MiB available, and about 3,800 with the run idle.
- **In the guests**, the domain controller used 1.1 GiB of its 2 GB, the file server 0.9 GiB of 2 GB and the
  workstation 1.4 GiB of 4 GB.
- **Storage**: the pool grew by about 13 GiB, of the 27 that were set aside.
- **A second pass** of `file_server`, `target_artifact`, `background_activity` and `scenario_ad04` took 4 min 33 s and
  changed nothing. The gate then took 56 s, and the retest 78 s.
- **The shared devices of ADR-0048 had never worked.** Their tasks were created, their accounts logged on, and Windows 11
  kept every task in a queue: nobody had ever logged on at the console, so its first-run setup was not over. One logon
  there ended it, also after a restart. `common` does it by itself since then, and `background_activity` fails if a
  device does nothing. The times above are from before that.
- **The `default` variant**, deployed afterwards with that change, took 46 min 49 s, with 3,509 MiB available at the least.
  `common` took 6 min 55 s. The Administrator was logged on 7 seconds after Windows started, but Windows 11
  starts WinRM more than two minutes later, and Ansible waits for it.
- `adlab destroy` left no VM, disk or confidential file; the first took 8 seconds.

## 2026-12-29 — plan day 43: AD-03 at the limit of 16 GB

`adlab deploy AD-03 --variant default`, seed 251462778, from nothing to READY without being resumed: 42 checks
of G0 to G5 in PASS. Four VMs (10 GB) and 30 users; nothing else ran on the host but OPNsense and the
controller. `adlab plan` had approved it, with 10 of 10.1 GB. The host's memory was read every 5 seconds,
and each guest's once the run was READY.

**It fits, and the sizes stay.** The host never had less than 1.7 GiB available and never used its swap.
Processes waited for memory for 0.3 s in all.

| Phase | Time | Least memory available |
|---|---|---|
| containment and provisioning | 45 s | 11,040 |
| bootstrap | 11 min 37 s | 1,728 |
| common | 2 min 29 s | 1,762 |
| ad_ds | 13 min 7 s | 2,696 |
| synthetic_identities | 2 min 50 s | 2,981 |
| domain_member | 3 min 33 s | 1,819 |
| local_administration, laps_member | 1 min 42 s | 2,664 |
| target_artifact, scenario_ad03 | 1 min 7 s | 2,859 |
| gates | 1 min 36 s | 3,031 |
| **total** | **38 min 51 s** | **1,728** |

- **KSM is still a cushion.** `ksmtuned` started it by itself, as day 18 foresaw, and it saved up to
  1.6 GiB. Whenever it had nothing merged (the first boot, and after the restarts) 1.7 to 1.9 GiB were
  available. Its counter is refreshed only by a scan, so it still shows the old saving after a restart.
- **The tight moment is the first boot**, with all four VMs resident at once. The two deployments of day 42
  went down to 1.4 and 2.1 GiB, by Proxmox's own one-minute figures.
- **In the guests**, each member used 0.9 GiB of its 2 GB, the domain controller 1.2 GiB of 2 GB and the
  workstation 1.45 GiB of 4 GB. The members could go down to 1.75 GB, ADR-0019's fallback, if the host ever
  has less to give.
- **What can stop a run is the admission, not the memory in use**: 0.3 GiB more taken on the host, by the
  gateway, the controller or another VM, and `adlab deploy` refuses AD-03.
- **The estimate `adlab plan` prints now goes up to READY**: 35 minutes for AD-01, which took 34 and 37 on
  day 40, and 38 for AD-03. It was 31 and 34, without the gates.
- `adlab destroy` left no VM, disk, secret or reservation. `adlab reset` was proved with AD-01.

## 2026-12-27 — plan day 48: how much a run's disks grow

The largest use of `local-lvm` that Proxmox recorded in each half hour (`rrddata`, one month), across some
ten cycles of AD-01's three VMs, linked clones all of them.

- Empty, with the three templates, the gateway and the controller: **60.1 GiB**. With a run: **72 to
  73.4 GiB**, whether it lived one hour or several.
- A run therefore takes at most **13.3 GiB**, 4.4 for each VM, against 174 GiB of disks.
- Almost all of it is written while the run is built: the first boot, the promotion and the restarts.
- No run was used by a student for a whole session yet. Measure again after the first training.

## 2026-12-27 — plan day 35: AD-01 deployed by `adlab deploy`

`adlab deploy scenarios/AD-01-cerberus/manifest.yaml`, seed 82914, hardened variant, on the
controller with ADMIN_PATH on. The same three VMs and 25 users as on day 25; nothing else ran on the
host but OPNsense and the controller. The times are those of the run's own `events.jsonl`.

| Phase | What | Time |
|---|---|---|
| provision | definition, secrets, `terraform plan` and `apply` (3 linked clones) | 9 s |
| bootstrap | first boot until WinRM answers on all three, then new Administrator passwords and no more cloud-init drive | 10 min 24 s |
| common | baseline of the three hosts | 1 min 56 s |
| ad_ds | AD DS role, the forest, its reboot, readiness, time, DNS | 11 min 54 s |
| synthetic_identities | OUs, groups and 25 users | 2 min 1 s |
| domain_member | DNS, join and reboot of `app01` and `ws01`, secure channel, time | 3 min 8 s |
| service_accounts | the scenario's service accounts | 11 s |
| app_iis | the web application on `app01` | 1 min 5 s |
| target_artifact | the training's target file | 22 s |
| scenario_ad01 | the hardened variant | 1 s |
| **configured** | **from nothing to VALIDATING** | **31 min 10 s** |

- **The estimate `adlab plan` prints is now 31 minutes**: day 25's 27 ended at a ready domain,
  before the application and the scenario existed.
- **Taking the hosts over costs 3 min 18 s** (ADR-0026). The first boot and the new passwords took
  7 min 6 s, close to day 25's 6 min 36 s; the rest is the restart of the three VMs that removes
  their configuration drive, and the wait until they answer again.
- Accounts got faster (2 min 1 s against 3 min 12 s).

## 2026-11-30 — plan day 25: a timed full cycle of AD-01

`scripts/timed-cycle.sh lab-local-01-ad01-0001 scenarios/AD-01-cerberus/manifest.yaml`, run on the
controller with ADMIN_PATH on, from an empty run to an empty run. The run has a domain
controller (WS2022, 2 GB), an application server (WS2022, 2.5 GB) and a workstation (Windows 11,
4 GB), and 25 synthetic users. Nothing else ran on the host but OPNsense and the controller.

| Phase | What | Time |
|---|---|---|
| provision | `run.sh plan` + `apply` (3 linked clones, 4 passwords) + `inventory` | 11 s |
| first boot | until WinRM answers on all three, which is the Windows 11 workstation's first boot (specialize, OOBE, `SetupComplete`) | 6 min 36 s |
| identities | `adlab identities`: `identities.json` and the users' passwords | < 1 s |
| common | `common.yml` on the three hosts | 1 min 49 s |
| ad_ds | AD DS role, the forest, its reboot, readiness, time, DNS | 11 min 59 s |
| org | 7 OUs, 6 groups and 25 users (about 6 s a user) | 3 min 12 s |
| members | DNS, join and reboot of `app01` and `ws01`, secure channel, time | 3 min 13 s |
| **configured** | **from nothing to a ready domain** | **27 min** |
| rerun | the whole `site.yml` again: `changed=0` on every host | 4 min 18 s |
| check | `check-dc.yml`: dcdiag, time, DNS | 14 s |
| destroy | `run.sh plan --destroy` + `apply` | 7 s |
| total | | 31 min 39 s |

- **The promotion dominates** (44% of the configured time), then the first boot (24%). Both run
  one host at a time on their critical path: the workstation's first boot and the DC's promotion
  overlap nothing.
- **What an estimate can use**: 27 minutes for a three-VM run with one domain controller and 25
  users; about 6 seconds per extra user; about 3 minutes per extra member (joins run in
  parallel, so more members add little while CPU lasts); and about 5 minutes for a rerun.
- **Destroy is instant** (7 s) because Terraform stops the VMs instead of shutting them down.

## 2026-11-29 — plan day 18: a domain controller, a member and a workstation

**Setup.** Three linked clones made by the Terraform `vm` module (a throwaway stack, run tag
`d18-ram-0001`, no password: each Administrator kept specialize's random one):

| VM | Template | VLAN, address | vCPU | RAM |
|---|---|---|---|---|
| 1001 `dc01` | 9001 `tpl-ws2022-core-r001` | 30, 10.29.30.10 | 2 | 2 GB |
| 1002 `srv01` | 9001 | 20, 10.29.20.10 | 2 | 2 GB |
| 1003 `ws01` | 9011 `tpl-win11-ent-r001` | 10, 10.29.10.10 | 2 | 4 GB |

`dc01` was promoted to the first domain controller of a throwaway forest, `d18.test`
(`Install-ADDSForest` with DNS, through the guest agent), and rebooted. OPNsense (201) and the
controller (LXC 200) ran as usual; nothing else did. Host figures come from `/proc/meminfo` and
each VM's `smaps_rollup`, guest figures from `Win32_OperatingSystem` and the memory counters,
all read through the guest agent (no logon, no WinRM).

### Host side: every Windows VM costs its whole allocation

| | Baseline (OPNsense + controller) | 3 VMs, settled, KSM off | 3 VMs, KSM forced (3 full scans) |
|---|---|---|---|
| Host available | 12,445–12,889 | 4,581 | 5,975 |
| OPNsense RSS (1,536 allocated) | 1,464 | 1,464 | 1,398 |
| `dc01` RSS (2,048) | — | 2,036 | 1,847 |
| `srv01` RSS (2,048) | — | 2,035 | 1,870 |
| `ws01` RSS (4,096) | — | 4,085 | 3,952 |
| KSM saving (`pages_sharing`) | — | 0 (`run=0`) | 1,041 |

- **Resident equals allocated.** Windows touches all of its memory at boot, so each VM's RSS is
  its allocation within 12 MiB. The budget's arithmetic by allocation is exact, not pessimistic.
- **KSM stays off on its own here.** `ksmtuned` starts it only below 20% free memory (about
  3.1 GiB), and the three VMs left 4.5 GiB. A full AD-03 (10 GB of VMs) would leave about 2.6 GiB,
  so it would start there.
- **Forced on, KSM saved 1,041 MiB in 7 minutes**: 563 from `dc01`, 580 from `srv01`, 255 from
  `ws01`, 249 from OPNsense. That is less than the guests' free memory because most of it sits in
  transparent huge pages (3.5 of `ws01`'s 4 GB), which KSM must split before it can merge. It
  stays out of the budget, as ADR-0019 says: a cushion, not capacity.
- **Proxmox's own use**, re-measured with only OPNsense and the controller up: **1.5 GiB
  resident**, plus about 0.55 GiB of host pages already in swap. The budget keeps 1.8 GiB,
  because the swapped pages come back when the services wake and the specification forbids
  relying on swap.
- **The controller** used 11–15 MiB of anonymous memory and 22 MiB of kernel memory, plus page
  cache, against its 0.5 GB limit, while idle. Terraform and Ansible runs will use more.

### Guest side: what each one uses of its allocation

| VM | In use | Available | Committed | Top working sets |
|---|---|---|---|---|
| `dc01`, 16 min after promotion | 1,259 of 1,980 | 688 | 1,182 | Defender 266, lsass 76, DNS 70 |
| `dc01`, 24 min | 1,109 | 849 | 1,089 | Defender 245, lsass 73, DNS 70 |
| `srv01`, 23–31 min after boot | 879–900 | 1,060–1,076 | 852–862 | Defender 241–261 |
| `ws01`, 21–29 min after boot | 1,925–2,251 | 1,753–2,101 | 1,532–1,752 | Defender 452–578 |

- A fresh **domain controller** fits 2 GB with 0.7–0.85 GiB to spare; its own services (lsass,
  DNS, ADWS) add about 0.2 GiB to a plain Core server.
- A **member** uses under 0.9 GiB, so 1.75 GB (AD-03's fallback) would still leave 0.85 GiB.
- The **workstation** still had Defender scanning after its first boot, at up to 2.25 GiB in use
  and up to 13,500 page reads per second. 4 GB holds it; 2.75 GB would leave about 0.5 GiB at
  that peak.

### CPU

Settled, with KSM off, the host ran at about 44% busy (load 1.3–1.9 on 4 threads). Most of it was
`ws01` at about 90% of one core, Defender's first-boot scan. With `ksmd` forced to scan quickly,
system time rose to 40%. Ten vCPUs on four threads was not a problem with these VMs mostly idle.

### Clean-up

`terraform destroy` removed the three VMs in 5 seconds. Afterwards no VM carried a `run-*` tag, no
`vm-100x` volume was left, and the pool held only the five templates. The guests carrying `adlab`
were the controller and OPNsense, both tagged `adlab;infra`. KSM was handed back to `ksmtuned`
(`run=0`, `pages_to_scan` 100).
