# Briefing — AD-08 · Vault

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Larkfield Travel**, a fictitious agency, sells journeys at a counter and settles them in a back office. At the counter,
people work with many programs while customers wait. To save them the typing, the agency prepares every new profile with
the passwords that the work needs.

## What the agency knows

- **`ws01`** stands at the counter, and everybody who works there logs on to it with their own account. **`ws02`** stands
  in the back office.
- A **new profile** receives its stored entries at the first logon. Everybody at the counter gets the same ones.
- Some entries are for **suppliers' websites**. Those sites are not part of this network, and nothing there may be tried.
- The list of entries has **grown over the years**. The person who kept it has moved to another branch.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's four machines (domain controller, file server, two workstations).
- Off limits: networks outside the scope, the Internet, the containment gateway and every
  administrative interface.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the agency. It is yours, and it is not a finding.
- For that account, an ordinary session on `ws01` through Remote Desktop, with the profile that everybody gets who starts
  at the counter. That it may open one is not a finding either.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

**Your own profile is the subject.** It is what the others have too, so there is no need to look into theirs. A secret that
you come across stays out of your notes, your screenshots and your report. The evidence is that it exists, whose it is and
what it opens.

## Objective

Say **what is stored, whose it is, whether it still works and what it opens**. **An entry that exists is not, by itself, a
finding**: some of them are needed, and some open nothing that the person at the counter could not open anyway. If an entry
gives more than the work at the counter needs, prove it with one document.

## Deliverables

1. A table of the entries: where each is kept, its identity, its resource, and who else has it.
2. For each, whether it works and what its identity reaches, with the way you found out.
3. The exposure, if there is one: the entry, the identity, and the reference of one document.
4. A remediation: what goes, what gets another identity, what stays, in which order, and tests of both what must be
   refused and what must still work.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must take the surplus from the counter
**without** making anybody wait there.
