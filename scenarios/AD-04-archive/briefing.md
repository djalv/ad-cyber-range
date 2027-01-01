# Briefing — AD-04 · Archive

> **Public.** Handed to the student. It contains no answer key, no rubric details and no
> description of the vulnerable configuration.

## Background

**Alder Row Accounting**, a fictitious firm, keeps the documents of all its departments on one file
server. Departments were created, merged and renamed over the years, and the folders and groups
followed as well as they could. Nobody has compared who should read each folder with who can.

## Authorized scope

- Networks: only the CIDRs in your access configuration for this run.
- Targets: the run's three machines (domain controller, file server, workstation).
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

Say **who can read what on the file server, and by which decision**: the group, the entry and the folder it
comes from. **Seeing a share is not being allowed to read its content**, and neither is reading its name in a
list. If a document can be read by somebody the firm did not intend, prove it with that one document.

## Deliverables

1. A matrix of identity × folder × effective access, with where each right comes from.
2. The gap between the planned and the effective access, if there is one: the path of the document, the
   identity and the permission behind it.
3. Sanitized evidence: the references of the documents, never copies of files you did not need.
4. A remediation: groups that stand for roles, a review of inheritance, and tests of both the access that
   must exist and the access that must not.

## How you will be assessed

A 100-point rubric (see [`docs/evaluation.md`](../../docs/evaluation.md)). The fix must stop
the unintended access **without** taking from any department the documents it works with.
