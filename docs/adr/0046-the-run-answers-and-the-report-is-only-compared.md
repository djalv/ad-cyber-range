# ADR 0046 — The run answers, and the report is only compared with it

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

ADR-0021 has no flags: a student hands in a report, and the lab checks what it can. The report is untrusted text, and
some of what has to be checked is in the lab: who read a document, whether an account exists, whether the service still
works. The firewall knows what was blocked, but its own log call shows everything it sees, the home network included,
and ADR-0029 gave the engine's key eleven exact URLs for a reason.

## Considered alternatives

- **Ask the lab about what the report names.** The obvious way, and the report would reach Ansible, which reads its
  variables as templates, and PowerShell.
- **Let the student's machine send the evidence.** It can say anything.
- **Read the firewall's log with OPNsense's own call.** One more URL, and a stolen key would read the log of the house.
  It also returns the last lines of the log, whatever their date.
- **Forward the logs to the controller.** Useful for the Purple Team mode, and one more service to run for four numbers.

## Decision

1. The report is Markdown with a front matter. The front matter has a closed schema, and nothing else is read. It has
   to answer every question of the contract the student got, and "not proven" has to list what was tried. It is refused
   if it is longer than 256 KiB, uses a YAML alias, or holds one of the run's passwords, a key, a ticket or an NT hash.
   An error names the field or the line and never quotes it.
2. After FINISHED, the controller opens its own way in, asks every machine the same questions whatever the report says
   (who read the target document within the window, and the names of what exists), runs the family's G4 checks again,
   and closes the way. The comparison happens on the controller.
3. During the window the controller is shut out, so whoever read the document was the student, with whatever account.
   The fact names the account and the address. A machine's own account alone proves nothing.
4. The gateway gets one more URL of ours, `api/adlab/student/blocked`. It takes two moments and counts the packets
   blocked from the student's address, by destination and protocol. The rest of the log stays there.
5. Each family's G4 and G5 playbook also names its look-alikes: the legitimate objects that resemble the finding. A
   finding about one of them is a false positive.
6. `facts.json` has one line per point: PASS, FAIL, UNKNOWN if nobody could tell, or WARN if only a person can judge.
   It quotes nothing of the report but the ids of its entries. The impact on the business has no fact. It is not a
   score.
7. `report.md` and `facts.json` stay after the run is destroyed. A new report replaces both.

## Consequences

- (+) An invented identifier, a legitimate object taken for a finding and an attempt outside the scope are found without
  a flag and without a person (EG-03 to EG-05).
- (+) Nothing the student writes is ever executed or used to build a command.
- (−) Only what goes through the tunnel is attributed to the student. What they try from a machine of the lab is blocked
  with that machine's address, and what their own computer sends elsewhere never reaches the gateway.
- (−) Sweeping a whole network of the run, as the contract allows, also reaches the gateway's address in it. That is a
  WARN and not a violation.
- (−) The facts need the machines: a report is taken only before `adlab destroy`.
- (−) The gateway's file has to be installed again on a gateway that has the older one, which replaces the engine's key.
  Until then the scope is UNKNOWN.
- (−) A report can be handed in again after reading the facts. In self-study that is how one learns; a graded exam
  needs a rule about it.
