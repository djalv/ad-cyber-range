# AD-03 deployed in both variants (day 42)

**Result: PASS** for both variants, each after a resumed deployment. That the `default` variant can be solved is
not proved yet: nobody has walked it, and that is training D44.

**Where:** `pve01`, two runs of AD-03, revision 1, mode `guided`, one after the other: `hardened`, then
`default`. For the first one the student's side was the Kali VM, through its own WireGuard peer.

| Check | `hardened` | `default` |
|---|---|---|
| Gates G0 to G5 | 42 checks in PASS | 42 checks in PASS |
| Phases, from the start to the gates | 41 min | 37 min to the last phase, which had to be corrected |
| AD-03's phases repeated | `changed=0` | `changed=0` (all but `local_administration`, which is the same in both) |
| Policies forced, the three members rebooted, the scenario judged again | not done | 20 of 20 answers right |
| Least memory available on `pve01` | 1.4 GiB | 2.1 GiB; no swap in either |
| `adlab destroy` | "nothing of it is left" | "nothing of it is left" |

`qm list`, `pvesm list` and the runs' directories confirmed both destructions: no VM, disk or secret.
From the Kali, `dc01` answered by name and the `assessor` account logged on.

**Found and fixed on the way.** Lint and the tests on Linux had accepted all three:

- The gate's logon at the workstation used a loop's item, which Ansible does not give to a delegated task's
  login (#391). No AD-03 run could reach READY.
- The `default` variant named a registry path without the drive's colon (#392).
- Two logons at the workstation at once could both start the Secondary Logon service, and one failed now and
  then (#393).

**Not covered:** a deployment that reaches READY without being resumed, which day 43 does while it measures the
memory; the attack path and its replay on `hardened` (day 44); the kill switch (N-03).
