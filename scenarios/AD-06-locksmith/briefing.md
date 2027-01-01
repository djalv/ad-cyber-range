# Briefing — AD-06 · Locksmith

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Quillhaven Housing Association**, a fictitious organization, lets its help desk look after the passwords of its
staff, without making anybody at the help desk an administrator. Since then departments were reorganized, an outside
firm covered the evening shift for a year, and the person who set the permissions has left. Nobody has compared what the
help desk may do in the directory with what it is asked to do.

## The help desk's agreed work

The help desk is the group `SG-HELPDESK`. For the people of the association's departments it

- gives a new password to somebody who forgot theirs, and requires them to change it at the next logon;
- unlocks an account.

It does not create, move, disable or delete accounts, it does not decide who belongs to a group, and it does not look
after the accounts of administrators.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's three machines (domain controller, file server, workstation).
- Off limits: networks outside the scope, the Internet, the containment gateway and every
  administrative interface.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the association. It is yours, and it is not a finding.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

**The client allows one change, and only one.** Write down the state of the object before you touch it, and restore it
before the window ends. A new password cannot be taken back, so that no account of the client receives one from you.

## Objective

Say **who can change what in the directory, and how that differs from the work it was given for**. **A right over an
object is not, by itself, a finding**, and it does not make anybody an administrator of the domain. If a right reaches
further than its purpose, prove it with one change and one document.

## Deliverables

1. A table of who × right × object × origin, with the rights that Windows gives by default marked as such.
2. The help desk's rights compared with its agreed work: what fits, what is too much and what is missing.
3. The exposure, if there is one: the right, how it came to reach so far, the change you made and undid, and the
   reference of one document.
4. A remediation: the delegation as it should be, and tests of both what must be refused and what must still work.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must take away what the work does not
need **without** taking anything from the help desk that it does.
