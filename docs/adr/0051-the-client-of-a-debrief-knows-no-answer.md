# ADR 0051 — The client of a debrief knows no answer

- **Status:** Accepted
- **Date:** 2027-01-01
- **Deciders:** Platform maintainer

## Context

ADR-0022, item 8, allows a simulated debrief: for 15 minutes a language model plays the fictitious client's executive, and
the student presents the report. It did not say what the model may know, who ends the conversation, or what it is worth. A
review is one question and one answer. Here the student talks to the model, may ask it anything, and reads every word.

## Considered alternatives

- **Give the client what the reviewer gets.** The reviewer knows whether the variant had a weakness. Whatever a model
  knows, a conversation can get out of it, and a run with the same seed can be deployed again.
- **Continue the review's conversation.** One model would grade and play the client, and the student could argue about the
  points instead of explaining the result.
- **Let the model end the conversation.** A model has no clock, and some never stop asking.
- **Grade the debrief.** Nothing the lab measures says whether an explanation was good, so nothing could limit the points.

## Decision

1. `adlab debrief <run-id>` works in the states where a review does, and asks the same model with the same consent
   (ADR-0050).
2. The model gets the contract, the report, the facts and the conversation. All of it is in files the student may read. The
   answer key is not opened.
3. Each answer is a new request with the whole conversation as data. The instructions never change, and what the student
   says is not one of them. The model has no tools, and its answer has two fields: what the client says, and whether the
   client is done.
4. The engine keeps the time. The model hears how many minutes are left, and after 15 the next answer is the last one. The
   time the model takes to answer does not count, because a local model can need minutes.
5. The conversation goes to `debrief.md` in the run's directory after every answer, and it stays when the run is destroyed.
   A new debrief replaces it once the student gets an answer. `adlab report --export` does not copy it.
6. Nobody grades it. `adlab review` does not read it, and the client is told not to say how good an answer was.

## Consequences

- (+) Nothing the student says can make the model tell something new about the lab.
- (+) If the model fails in the middle, what was said is already written down, and the student says the last part again.
- (−) Each answer sends the report again. With a hosted model, a debrief costs about as much as one review per answer.
- (−) A model can leave its part. The student loses practice, and nothing else.
- (−) It was tried with an imitation of a model only. How well a real one plays the client is not known yet.
