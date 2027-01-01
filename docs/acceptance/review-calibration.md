# Calibration of the AI reviewer

**Result: not calibrated.** No report was graded by hand yet, because the trainings of AD-01 (day 28) and AD-03 (day 44)
have not happened. Until this record says otherwise, the points of `adlab review` are one opinion that nobody checked, and
the command says so too.

ADR-0022, item 10, asks for this before anybody trusts the points. A calibration is about one model and one rubric:
`review.json` names both, in `model` and `rubric_sha256`. When either changes, start again.

## Limits

| What | Limit |
|---|---|
| Total, by hand against the model | 10 points of difference at most, in every report |
| Each dimension, by hand against the model | one anchor at most, in every report |
| The same report reviewed twice (RV-06) | the same two limits, between the two reviews |

An anchor is none, half or all of a dimension's points, as [evaluation.md](../evaluation.md#ai-assisted-review-adr-0022)
describes them. Points between two anchors count as the nearest one, and as the higher one in the middle.

## How to do it

You need three reports: the one from AD-01, the one from AD-03, and a weak one. Write the weak one for either run from
`docs/templates/report.md`: it says what was found, and leaves out how it was proven and what it means for the client.

1. Grade each report with the anchors **before** you run the reviewer, and write the points down. Whoever has read the
   model's points cannot grade without them any more.
2. Hand in the report and review it twice. A review replaces the last one, so keep a copy in between:

   ```bash
   adlab report <run-id> report.md
   adlab review <run-id> --json > first.json
   adlab review <run-id> --json > second.json
   ```

3. Do the same with the weak report. It replaces the good one in the run, so hand the good one in again at the end. In
   Exam mode the first report counts and cannot be replaced: use a run in another mode.
4. Fill in the tables below with the points that count (`points`), and never with a passage of a report.
5. If a limit is broken, find the dimension. Make its anchors clearer, in `adlab.scoring` and in `evaluation.md`, and
   repeat all the reviews: the digest changed.

## Results

| Model | `rubric_sha256` | Date |
|---|---|---|
| — | — | — |

| Report | By hand | First review | Second review | Widest dimension | Within the limits |
|---|---|---|---|---|---|
| AD-01 | — | — | — | — | — |
| AD-03 | — | — | — | — | — |
| Weak | — | — | — | — | — |

## The debrief

`adlab debrief` gives no points, so there is nothing to calibrate. It was tried with an imitation of a model (tests, and
over a local socket). With a real one, write here whether the client kept its part, asked about the business, and gave
nothing away.

| Model | Date | What happened |
|---|---|---|
| — | — | — |
