# ADR 0022 — Post-engagement AI reviewer (assisted review)

- **Status:** Accepted
- **Date:** 2026-11-24
- **Deciders:** Platform maintainer

## Context

The specification uses AI for installation, diagnostics and operation (chapter 14), not for
evaluation. It also states that the quality of reasoning, the impact assessment and the clarity
of a report need human review or a carefully designed rubric (§8.2), and ADR-0018 forbids
exposing the private manifest, the seed or the answer key in Blind and Exam modes. In
self-study, there is rarely a person available to review the report.

## Considered alternatives

- **Human peer review only.** The most reliable option, but not always available; still
  recommended whenever it is.
- **AI during the exercise.** Rejected: with access to the answer key it turns into a hint
  machine.
- **AI as the final grade.** Rejected: models vary between runs, tend to reward confident
  writing and can be steered by the report's own content.
- **AI after the engagement, as a second opinion, with the engine's facts taking precedence
  (chosen).**

## Decision

1. **When.** `adlab review <run>` exists only while the run is `FINISHED`, `REMEDIATING` or
   `DESTROYED`; the engine refuses it in any other state.
2. **Who.** A separate reviewer identity, never the MCP assistant the student uses.
3. **Inputs.** The sanitized report, the anchored rubric, the instructor manifest and
   `facts.json` (ADR-0021). No secrets, state or raw logs.
4. **What it judges.** Only what a machine cannot measure: coherent reasoning, whether the
   evidence supports the conclusion, impact tied to the business, a feasible remediation and
   clarity.
5. **Facts take precedence.** Points with an objective basis are capped by the facts: without a
   valid identifier, the AI cannot award Objectives. The AI never changes gates or severities.
6. **Output.** `runs/<id>/review.json` in a closed schema: a score per dimension, a
   justification quoting the report, suggestions, a confidence level and the model and version
   used. The score is advisory; the final decision is human.
7. **Anchored rubric.** Each dimension describes what earns zero, partial and full points.
8. **Simulated debrief.** Optional: the AI plays the fictitious client's executive for
   15 minutes, using the report and the facts; the transcript is saved with the run.
9. **Security.** The report is untrusted data: a closed output schema, a size limit, and no
   tools or network access to the lab. Using a hosted model requires telling the user (§14.7).
10. **Calibration.** Before the scores are trusted: grade at least three reports by hand and
    compare (a total difference of at most 10 points and at most one level per dimension);
    review the same report twice to measure variance. Recalibrate whenever the rubric or the
    model changes.
11. **Independence.** A replaceable adapter (an API model or a local one, ADR-0015); the
    platform works fully without AI.

## Consequences

- (+) Immediate qualitative feedback in self-study, plus debrief practice, which PNPT requires.
- (+) Compatible with ADR-0015 to ADR-0018: nothing is exposed before `FINISHED`.
- (−) AI scores are noisy; they need calibration and remain advisory.
- (−) One more surface to test against instructions embedded in a report.
- New acceptance criteria RV-01 to RV-06 (specification v1.2, chapter 15).
