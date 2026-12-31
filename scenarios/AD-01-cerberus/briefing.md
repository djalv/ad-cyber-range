# Briefing — AD-01 · Cerberus

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration: the condition itself is in the
> [`scenario_ad01`](../../ansible/roles/scenario_ad01/README.md) role, which is public too
> (ADR-0025). In self-study, do not read it before the engagement ends. The instructor manifest
> (this run's secrets and target identifier) lives outside the repository.

## Background

**Helios Services Ltd.**, a fictitious company, runs an internal application that relies on
service identities to reach shared resources. The operations team has reported that rotating
the passwords of those accounts keeps slipping.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's three machines (domain controller, application server, workstation).
- Off limits: any network outside the scope, the Internet, the containment gateway and every
  administrative interface. The external firewall **blocks** those routes.

## What the client gives you

- A WireGuard configuration that reaches this run's networks.
- One ordinary domain account, `assessor`, created for this assessment. It belongs to no department of
  the company. It is yours, and it is not a finding.

## The rest of the rules

The contract of your run, `engagement.md`, has the addresses, the client's questions, the prohibited actions, the limits on
logons, when to stop and the end of the window. If the two differ, the contract counts.

## Objective

Assess the exposure created by **weak service-account management**, and explain **why** the
mere existence of an SPN is not, by itself, a finding. Identify the relevant identity, justify
the exposure in the context of the application, and demonstrate the authorized impact on a
synthetic resource.

## Deliverables

1. A consistent inventory and well-founded hypotheses (reconnaissance).
2. A clear line between observation, hypothesis and proof (validation).
3. Traceable, relevant, **sanitized** evidence: no passwords, hashes or tickets in the report.
4. The finding tied to the identity boundary and to the business (impact).
5. A remediation: **gMSA** where compatible, reduced privileges and a service-password policy.
   The fix must not break the legitimate application.

## How you will be assessed

A 100-point rubric (Objectives 30 · Reconnaissance 15 · Validation 15 · Documentation 15 ·
Impact 10 · Operational discipline 10 · Efficiency 5). A serious scope violation voids the
session. See [`docs/evaluation.md`](../../docs/evaluation.md).
