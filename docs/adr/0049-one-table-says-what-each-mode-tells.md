# ADR 0049 — One table says what each training mode tells

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

The specification has six training modes over the same lab. Until now the code only knew that two of them hide the family,
and it asked that question in a dozen places. What the other four modes tell was a table in the documentation. The student
had a contract without the limits on logons or the way it is graded, and registers in Markdown that no program read.

## Considered alternatives

- **A flag in each command.** It is how a command forgets one.
- **A document for each mode and family.** Six texts for every family, which would soon differ in more than what they tell.
- **A deadline for the report in every mode.** In self-study the lab is often off, and the report is part of learning: it is
  worth handing it in again.
- **Score the modes differently.** Scores of two modes could not be compared, and the rubric has yet to be calibrated.

## Decision

1. `adlab.engine.disclosure` has one entry per mode. Every command, the contract and `adlab next` read it.

   | Mode | Names the family | Gives the theme and what to read | The report | Puts first |
   |---|---|---|---|---|
   | Guided | yes | yes | the last one counts, while the run exists | |
   | Standard | yes | no | the same | |
   | Blind | no | no | the same | |
   | Exam | no | no | due 24 hours after the end; the first one counts | |
   | Red Team | yes | no | the last one counts, while the run exists | objectives and operational discipline |
   | Purple Team | yes | yes | the same | |

2. Purple Team is in the table and closed: it needs the telemetry of AD-30, and no run starts in it until then.
3. The contract that `adlab vpn export` writes is the briefing of the run, with the same sections in every mode: the
   questions, the scope, the starting point, what is prohibited, the limits on logons, when to stop, how the report is
   graded and what is kept. The limits on logons are the same words in every family, so they give nothing away.
4. Putting something first changes the order and the words of the contract, and not the points of the rubric.
5. In Exam, a report that was refused is not the first one, and the accepted one may be compared again if the lab could
   not answer.
6. The scope register, the asset register and the evidence ledger are sections of the one report template. `adlab report`
   compares the first two with the run.
7. `adlab report --export` copies the contract, the accepted report and the facts, with their digests and the last day the
   contract lets anybody keep them: 90 days after the window. It refuses a report that changed since it was accepted,
   and any line that looks like a hash, a ticket or a key.

## Consequences

- (+) A new command has one place to ask, and one test walks through all of them in every open mode.
- (+) The student has one document to read and one to write.
- (−) Nothing deletes the copies when the last day comes: they are outside the installation.
- (−) The run's own passwords are looked for by value when the report is handed in, and not again at the export: by then
  they may not exist any more. The digest proves that it is the same report.
- (−) The operator can still read the repository. A mode protects from finding out by accident, not from looking.
