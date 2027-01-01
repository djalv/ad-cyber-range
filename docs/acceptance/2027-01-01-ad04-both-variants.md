# AD-04 deployed in both variants (day 70)

**Result: PASS** for both variants, each from nothing to READY without being resumed. That the `default` variant can
be solved by a student is not proved yet: nobody has walked it, and that is training D71.

**Where:** `pve01`, two runs of AD-04, revision 1, one after the other and both destroyed: `hardened`, then
`default`. Nothing was tried from a student's machine.

| Check | `hardened` | `default` |
|---|---|---|
| Gates G0 to G5 | 38 checks in PASS | 38 checks in PASS |
| From nothing to READY | 40 min 29 s | 46 min 49 s |
| AD-04's four phases repeated | `changed=0` | `changed=0` |
| The gate repeated | 16 of 16 answers right | 16 of 16 answers right |
| The retest, with no fix applied | nobody has more than the plan gives | one exposure, the one the variant declares, by the path that gives it; the other six groups have none |
| Least memory available on `pve01` | 3.3 GiB | 3.4 GiB |
| `adlab destroy` | "nothing of it is left" | "nothing of it is left" |

`qm list`, `lvs` and the runs' directories confirmed both destructions: no VM, disk or confidential file, and no way into
the lab open.

**Found and fixed on the way:** the shared devices of the background activity did nothing in the first run, and every
check had passed (#467). The second run has the fix: its three devices ran during the deployment, nobody was left at the
workstation's console, and the password of the automatic logon was gone from the registry.

**Not covered:** `adlab retest` itself, which needs a report (the same playbook ran by hand); the retest after a fix; the
engagement seen by a student (day 71).
