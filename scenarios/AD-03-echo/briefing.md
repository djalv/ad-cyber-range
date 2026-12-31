# Briefing — AD-03 · Echo

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Echo Accounting**, a fictitious firm, keeps its clients' documents on one server and its own books
on another. Its help desk manages every machine with inconsistent local administration practices.
Similar account names show up on different hosts.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's four machines (domain controller, two member servers, workstation).
- Off limits: networks outside the scope, the Internet, the containment gateway and every
  administrative interface.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the company. It is yours, and it is not a finding.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

## Objective

Document **which fictitious resources are actually reachable**, and tell apart a logon,
administrative membership and elevated execution. Show that **similar account names on
different hosts do not make them the same identity**. Prove the unintended access without
disrupting legitimate administration.

## Deliverables

1. An identity × host × proven-access matrix.
2. The distinction between local and domain credentials, backed by evidence.
3. Sanitized evidence: no authentication material in the report.
4. A remediation: **Windows LAPS**, independent credentials and separate administrative
   accounts.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must stop
the unintended access **without** disrupting legitimate administration.
