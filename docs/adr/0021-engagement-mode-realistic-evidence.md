# ADR 0021 — Engagement mode: realistic objectives and evidence instead of flags

- **Status:** Accepted
- **Date:** 2026-11-24
- **Deciders:** Platform maintainer

## Context

Classic labs mark completion with flags. Real systems have none: an engagement ends when the
contracted window closes and the client's questions have answers, including "this could not be
proven within the window". PNPT follows the same model (a scope, a report and a debrief, no
flags), and the specification already says that Domain Admin is not a universal goal (§1) and
that evaluation rests on evidence (§8).

Self-study has no client and no evaluator. Removing flags without a replacement would remove
any objective proof that the objective was reached.

## Considered alternatives

- **CTF-style flags.** Simple, automatic verification, but it trains token hunting rather than
  answering a client, and it measures neither scope discipline, false positives nor impact.
- **Self-assessment against the rubric only.** Realistic, but with no objective input at all;
  the student grades their own work with nothing to compare it to.
- **Engagement mode with hidden verification (chosen).** The student sees only what a real
  client would provide, and the lab measures whatever can be measured.

## Decision

1. **A contract per run.** Every family publishes an `engagement.yaml` with the fictitious
   client's context, two to four client questions, the scope, a time window, prohibited actions
   and stop conditions. The engine instantiates it per run. "Not proven within the window,
   after attempts X and Y" is a valid, documented answer.
2. **An explicit end.** The engagement ends with `adlab finish` or when the window closes,
   whichever comes first: access is revoked and the run moves to `FINISHED`. The timer lives
   on the controller, while the blocking rules stay independent of it (ADR-0012).
3. **Evidence without flags.** Each target is a believable artifact (a fictitious payroll
   spreadsheet, a contract, an invoice) carrying a unique per-run identifier derived from the
   run secret, not from the public seed, and recorded in the private manifest. Target objects
   have auditing (SACL) enabled.
4. **A structured report.** Markdown with front matter: an answer to each question, findings
   that reference objects, evidence identifiers, impact and remediation. The template lives in
   the repository.
5. **Facts measured by the lab.** `adlab report` writes `facts.json` with: whether the cited
   identifier is valid; audit events confirming access by the student's identity; out-of-scope
   attempts (firewall blocks attributed to the student's peer); whether G4 still passes at the
   end; findings that match distractors in the private manifest (false positives); time used.
6. **A retest of the fix.** A new optional `REMEDIATING` state follows `FINISHED`: access
   reopens, after G2 passes again, with a lab administrative credential issued per run and
   revoked at the end. The student applies their own recommendation; `adlab retest` runs the
   private check of the risk condition plus G4. The result goes into `facts.json`, and the run
   moves on to `DESTROYING`.
7. **Background activity.** The `background_activity` role simulates logons, share access and
   application use with dedicated synthetic accounts, through scheduled tasks on the existing
   VMs (no extra VM in the Basic profile). These accounts never touch target objects and are
   excluded from the audit tally.

## Consequences

- (+) Training demands what real work demands: answer the client, stay in scope, invent no
  findings and fix the problem without breaking the business.
- (+) Operational discipline, validation and part of objectives get objective input.
- (−) More work in the engine and the roles: about five extra days in the plan.
- (−) Reports must follow the structured template to be verifiable.
- (−) Auditing grows the event log; runs are short, so the impact is acceptable.
- New acceptance criteria EG-01 to EG-06 (specification v1.2, chapter 15).
