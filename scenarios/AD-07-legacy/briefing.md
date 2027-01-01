# Briefing — AD-07 · Legacy

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Thornmere Dairy Cooperative**, a fictitious organization, collects the milk of its members every morning. A program plans
the rounds during the night. It was written many years ago by a firm that no longer exists, and it has been moved from
server to server since, by whoever was there. It has never stopped. That is why nobody has looked at how it is installed.

## What the cooperative knows

- The **round planner** runs on `app01` as a Windows service. Without its plan the tankers do not leave.
- Beside it there is a **test copy**, the service `RoundPlannerTest`. It is installed in the same way, and its plans go
  nowhere. You may use it for a demonstration.
- A few **other services** of the cooperative run on the same server. They must not be disturbed.
- The staff of Operations log on to the server with ordinary accounts to read the plans.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's three machines (domain controller, Windows server, workstation).
- Off limits: networks outside the scope, the Internet, the containment gateway and every
  administrative interface.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the cooperative. It is yours, and it is not a finding.
- For that account, an ordinary session on `app01` through Remote Desktop, such as the staff of Operations have. That it
  may open one is not a finding either.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

**Read everywhere, change only the test copy.** Write down its first state before you touch it, and restore that state
before the window ends. The round planner itself and every other service stay as they are.

## Objective

Say **which services run on the server, as whom, and who decides what they run**. **A service with many rights is not, by
itself, a finding**: most of those that came with Windows have them. If an ordinary account can obtain more rights than its
own, prove it on the test copy with one document, and say where the consequence ends. A server is not a domain.

## Deliverables

1. A table of the services: identity, program, and who may change the service, its files and its settings.
2. The comparison: what each of the cooperative's own services needs, and what it has beyond that.
3. The exposure, if there is one: the right that causes it, the demonstration on the test copy, the reference of one
   document, and what it means for this computer and for the domain.
4. A remediation: how each service should be installed, in which order to change it, and tests of both what must be
   refused and what must still work.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must take away what the services do not
need **without** losing one night's plan.
