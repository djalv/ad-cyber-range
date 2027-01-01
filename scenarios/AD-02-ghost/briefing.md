# Briefing — AD-02 · Ghost

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Hollin Moor Surveyors**, a fictitious firm, moved its office to the present domain from an older network. So
that older programs kept working, some accounts were excused from rules that apply to everybody else. Most of
those programs have been replaced since. The person who kept the list of exceptions has left, and the list with
them.

## What the firm still knows

- The **plotter station** is older than the domain and cannot be updated. Its account needs an exception until
  the station is replaced. The firm knows this and has accepted it.
- The **nightly copy** of the documents runs under an account of its own.
- People log on at ordinary workstations and need no exception.
- Whatever else was set for the move should have ended by now. Nobody has checked.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's three machines (domain controller, file server, workstation).
- Off limits: networks outside the scope, the Internet, the containment gateway and every
  administrative interface.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the firm. It is yours, and it is not a finding.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

**Change nothing.** You may read an exception and use what it allows, within the limits of the contract. You may not set
one, and you may not remove one.

## Objective

Say **which accounts are excused from which rule, for what purpose, and what follows from it today**. **An exception is
not, by itself, a finding**: it may be known, needed and harmless. Write down what you observed and what you conclude from
it in different columns. If an exception exposes something, prove it with one document.

## Deliverables

1. A table of the accounts under an exception: setting, purpose, whether the purpose still exists, and what you
   conclude, with the accounts that are in order marked as such.
2. The conditions: what each exception allows, to whom, and what else has to be true.
3. The exposure, if there is one: the account, the steps in order, and the reference of one document.
4. A remediation: what ends, in which order, what replaces it, and tests of both what must be refused and what
   must still work.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must end the exceptions that nobody needs
**without** stopping a person or a program that the firm still uses.
