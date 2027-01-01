# ADR 0050 — The reviewer gives an opinion, and the facts limit it

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

ADR-0022 decided that a language model may review a finished report, with a published rubric, as advice. It left open how:
which model, how its key is kept, what it is sent, what stops a report from talking its way to a better grade, and what a
grade may never say. A report is text somebody wrote with an interest in the result, and it can hold instructions for the
model. The model can also be wrong by itself, and it tends to reward confident writing.

## Considered alternatives

- **Detect instructions in the report.** A list of suspicious sentences is always one sentence short.
- **Ask the assistant of ADR-0015 to do it.** The student talks to it, so it cannot hold the answer key.
- **Give the model tools to look at the lab.** The facts already say what the lab knows, and a model without tools can only
  answer.
- **The vendor's library.** It would be one more dependency for one request, and the second provider would still need its
  own code. The project already talks to Proxmox and OPNsense with the standard library.
- **Only a local model.** The controller has no graphics card, so many people would have no review at all.

## Decision

1. `adlab review <run-id>` works in `FINISHED`, `REMEDIATING` and `DESTROYED`. In any other state it stops before it opens the
   report or the answer key.
2. The model is one optional entry of the installation file, `reviewer`: Anthropic's API, or an Ollama server. Without it
   everything else works. The hosted one has a key of its own, `ADLAB_REVIEWER_KEY`, in the secret store.
3. The model gets the contract, the report, the facts, the theme and whether the variant had a weakness. It never gets the
   seed, the identifiers of the run, a password or a tool. The report is one string inside a JSON document, and the
   instructions are the same whatever it says.
4. If the data leaves the operator's network, the command says who gets it and asks. `--yes` answers for a script.
5. The answer has to follow a closed schema: a quote, a justification and the points for each dimension, suggestions and a
   confidence level. An answer that was cut, declined or malformed is an error, and the last review stays.
6. **Code has the last word on the points.** A report without a valid identifier gets none for Objectives, except where there
   was nothing to find and it cites nothing. A fact that says FAIL leaves at most half of its dimension. `review.json` keeps
   the model's own points next to the ones that count, and the reason.
7. The command looks for each quote in the report, and says so when it is not there.
8. The anchors are in `adlab.scoring`, the documentation has the same words, and `review.json` has the digest of everything
   the model was told. A calibration is about one model and one digest.

## Consequences

- (+) The most a hostile report can win is what an ordinary mistake of the model could give, and never the objectives.
- (+) A review can be done again after the run was destroyed: it needs only files that stay.
- (−) Whoever uses a hosted model sends it the report, and depends on that company's retention.
- (−) Within the limits, the points are still an opinion. Nobody has compared them with reports graded by hand yet: that is
  plan day 68, and until then the command says so.
- (−) Two providers are two formats to keep up with.
