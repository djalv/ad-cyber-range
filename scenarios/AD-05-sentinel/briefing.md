# Briefing — AD-05 · Sentinel

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Fulmar Island Ferries**, a fictitious company, hires, moves and lets go of people with the seasons. Each of
them needs an account to see the crew roster. The crew office assumed that IT closed the accounts of those who
left, and IT assumed that the crew office would say who they were. Nobody has compared the accounts with the
people.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's three machines (domain controller, internal service, workstation).
- Off limits: networks outside the scope, the Internet, the containment gateway and every
  administrative interface.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the company. It is yours, and it is not a finding.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

**Every wrong password counts against an account that may belong to somebody.** An account that you lock out is an
interruption of the client's work.

## Objective

Say **which accounts can log on, whom each one serves, and which rules protect it**. **An account without a recent
logon is not, by itself, a finding**, and neither is an account whose owner you could not name at first sight. If an
account that serves nobody can still be used, prove it with that one account and one record.

## Deliverables

1. An inventory of account × owner × state, with the evidence for each entry and what that evidence cannot say.
2. The effective password and lockout rules: where each comes from, whom it reaches, and what you could not read.
3. The exposure, if there is one: the account, what makes its use possible, and the reference of one record.
4. A remediation: an owner and an end for every account, rules that stop guessing, and tests of both who must be
   refused and who must still be able to work.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must end the access of accounts that
serve nobody **without** locking out anybody who works for the company.
