# ADR 0060 — The engine says whether to try again, and nobody guesses

- **Status:** Accepted
- **Date:** 2027-01-02
- **Deciders:** Platform maintainer

## Context

The specification (§14.6) allows another try only for an operation that is idempotent or for a recovery that a person
approved. Failures of authentication, containment and cost never justify endless tries, and an uncertain state stays
blocked until somebody looked. A client of the assistant got the code, the phase and the evidence, and had to conclude
the rest. A refused credential had the same code as any other failure of a provider. A conversation ended wherever the
model stopped talking, and an issue got whatever the reporter copied from a terminal.

## Considered alternatives

- **Let adlab try failed steps again by itself.** A deployment already continues where it stopped, when a person says
  so. Doing that without a person hides the first failure behind the last one.
- **Let a client ask for a resumption, like for a deployment.** It adds a second way to change a run, to save typing one
  command that the operator has to read anyway.
- **Put the advice in the text of the remedies.** A model reads advice, and a script cannot.
- **Send the bundle to the issue tracker.** It needs an account on the controller, and the reporter would see the text
  only after it left.

## Decision

1. The last operation of a run has a field `retry` with one of five values. A rule in the engine decides it, from the
   run's state and its steps:

| `retry` | When | |---|---| | `not needed` | it reached its end | | `after approval` | it stopped, and a person may
continue it with `adlab deploy --resume` or `adlab destroy` | | `correct first` | access was refused, there is no room,
or the same step stopped three times in a row with the same code | | `reconcile first` | nobody knows how it ended: it
goes on, or its process died | | `never` | the run was quarantined |

2. The rule does not stop a person. `adlab deploy --resume` works as before, because only they know what was corrected.
3. Nothing is added that tries again. adlab repeats two things by itself, and both end: it waits for the machines it has
   just made to answer, and for the containment probe to boot.
4. A provider that refuses the engine's account gives `error.credentials`, with remedies of its own. OPNsense answers a
   request without a valid account with its login page, which counts as the same.
5. `get_summary` closes a conversation about a run: the profile, the state, the gates that passed, what is pending, the
   next steps, the request that waits and where the briefing is. The next steps come from the register or the life
   cycle.
6. `adlab diagnostics export` shows the whole bundle of an issue, asks, and writes it to a new file that only its owner
   can read. It holds versions, the operation, the profile and the diagnostics, all sanitized already. A line that still
   looks like a secret stops it. Nothing is sent.

## Consequences

- (+) A client, a script and the operator read the same answer, and a model has nothing to conclude.
- (+) An issue has what a maintainer asks for first, and its author has read every line.
- (−) `retry` is a required field of `operation.schema.json`. No version was released with the schema yet.
- (−) Three is a choice. A flaky host may need a fourth try, which the operator is free to make.
