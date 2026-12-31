# ADR 0048 — The company moves by itself, and never reaches the exercise

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

ADR-0021 asks for background activity: without it, everything in the logs of a run is the student's, and nothing in the
directory is out of place. The activity has to cost no virtual machine, because AD-03 already takes all the memory of the
host. It must also leave three things as they are: the family's exposure, the audit of the target documents, which the
report is compared with (ADR-0046), and what `hardened` means.

## Considered alternatives

- **A machine that plays the company.** It is the most realistic one, and there is no memory for it.
- **Some of the company's users.** Their departments may read the target documents, so their activity could not be told
  from a student who took one of those accounts over.
- **A service that is always running, or a script in PowerShell.** Each start of PowerShell costs seconds of processor on
  a machine with two.
- **Random times.** Two deployments of the same seed would not be the same company.

## Decision

1. The role `background_activity` is a phase of every family, right before the scenario's.
2. Shared devices do it: the front desk, a meeting room and a kiosk in the lobby. Each has an account in an OU outside
   the company's staff, in one group of its own and not in Domain Users. The role stops if one of them is in another
   group, because every target document is given to a staff group.
3. A scheduled task on the workstation logs each of them on, opens its file on the `Common` share of the first server, and
   asks for the intranet's page if the family has one. It is one `cmd` command, for a second or so.
4. The first minute and the interval, from 7 to 29 minutes, come from the seed.
5. `Common` has the kind of file nobody tidies: an old telephone list, names in three styles, instructions that mention
   a printer that is gone. None holds a password or points at the exposure.
6. One or two accounts that nobody deleted stay in the directory. They are **disabled**, in no group but the default one,
   and have a random password.
7. `adlab report` leaves the devices' accounts out when it looks for who read a target document. They cannot read one; if
   that ever changed, it would still not count as the student's access.

## Consequences

- (+) The Security log and the web server's log have logons and requests that are not the student's.
- (+) It needs no other machine, and a second deployment of a seed is the same company.
- (−) Windows keeps the password of a scheduled task on the workstation, where its administrator can recover it. That is
  how it works in a real company too, and here it gives the `Common` share and the intranet, which every member of the
  staff has.
- (−) The activity is the same all day long: no lunch, no weekend.
- (−) A run deployed before this has no devices, and its report is compared as before.
