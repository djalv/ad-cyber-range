# ADR 0038 — A CRTE track after the four levels, and a run's own keys

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

The maintainer also studies for the CRTE. Of its 21 learning objectives, the 32 families practise seven well and
four in part. The others are theory only, or missing: the paths between domains and forests, sites, administrative
forests, delegated managed service accounts and Entra ID, and application control among the bonus topics.

Three things stood in the way. The identifiers stopped at AD-32. The issues of the plan already existed, and
their numbers are names people use. And no family handed out cryptographic material, while the key of a trust
and the key of the KRBTGT account are the very subject of two objectives.

## Considered alternatives

- **Putting the objectives into the existing families.** AD-24 would carry six of them. A blind exercise with
  six techniques does not tell which one was learned.
- **Renumbering the catalog by theme.** Cleaner to read, and it breaks every issue, branch and record.
- **Studying them on paper.** That is what the maintainer has now, and what the platform exists to improve.
- **Simulating the keys with markers.** It would hide the one thing the exercise is about: that whoever holds
  the key needs nothing else.

## Decision

1. **A fifth level, `crte`, with AD-33 to AD-42**, done after the Advanced level. One technique per lab, on the
   smallest topology that holds it, with one three-hour engagement and its report on the same day.
2. **AD-07, AD-08, AD-13 and AD-17 gain new variants** instead of new families, because the objective is another
   side of what they already teach.
3. Every family keeps the project's cycle: study text, then lab, then training. The maintainer writes each
   `default` variant.
4. **A task that joins the plan later is numbered after the last one**, wherever it falls in the order of the
   work. No existing number changes.
5. **A run's own keys may be used inside the run**, only in a family whose engagement contract says so. They are
   never written to a report, an issue or the repository; the report check refuses key material; gate G6 proves
   that the domains they belonged to are gone. Keys of another run, of the platform or of the tenant stay out of
   scope, and for every other family nothing changes.
6. **An objective counts as covered** when one of its families has been trained on, with a report and a retest
   that passed. [docs/crte-track.md](../crte-track.md) keeps the account.
7. The track uses no material of the course or its exam. Its scenarios and texts are the project's own, from
   public documentation, and it claims no official coverage.

## Consequences

- (+) Every objective has at least one family that practises it, and a gap is visible.
- (+) Most of the track fits at home: 4 to 10 GB per run by the planning estimate.
- (−) 43 more tasks, and the stable release moves from 4 to 15 March 2027.
- (−) The plan's numbers no longer follow its order. The order is in the workbook's schedule and in the board's
  Priority.
- (−) AD-40 depends on an update level: the update for CVE-2025-53779 (August 2025) changed the technique. The
  family records the build it runs, and its text teaches both states.
