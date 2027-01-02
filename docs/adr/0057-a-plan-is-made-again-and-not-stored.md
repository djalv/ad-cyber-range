# ADR 0057 — A plan is made again, and not stored

- **Status:** Accepted
- **Date:** 2027-01-02
- **Deciders:** Platform maintainer

## Context

An assistant should get from “24 GB free” to a plan that a person can approve (spec §14.4), and it may only read
(ADR-0016, ADR-0056). ADR-0017 binds an approval to a `plan_id`, and any change to the plan has to invalidate it. What
was open is where a plan lives, what its id follows, what blocks it, and how the student's assistant differs from the
operator's.

## Considered alternatives

- **Store each plan.** A question would write a file, somebody would have to delete it, and a stored plan can be older
  than the installation it was made for. It would have to be made again anyway to find that out.
- **An id that is a plain digest, like the installer's.** The installer shows its plan to the operator. This one goes to
  a hosted model, without the addresses. From a plain digest and the rest of the plan, somebody could find them by
  trying.
- **An id that follows the blockers too.** It would change whenever the host's free memory does, and no approval would
  last a minute.
- **Offer a smaller size of a family that does not fit.** No gate was ever accepted at that size, and the specification
  forbids it.
- **Two programs, one for each identity.** Twice the code for the same table.

## Decision

1. `create_plan` stores nothing. `get_plan` makes the plan again and compares the ids. If they differ, the answer is the
   error `error.plan-changed`, and never a plan that looks like the old one.
2. The id is the family and the first 12 digits of an HMAC with the key of the pseudonyms (ADR-0055). It follows the
   version of adlab, everything in the compiled run, with its names and addresses, and the whole installation file. It
   does not follow what the host answers at the moment.
3. A plan says what would change, what it costs and what the risks are, in sentences written beforehand. `blockers` has
   every check that blocks a release, an active run, and memory, storage or templates that are not there now. Each one
   is a diagnostic with its code. A fact nobody could read blocks as well.
4. A family that needs more than the installation file gives to a run has no plan. The error says how much is missing.
5. A family has one size, the tested one. `recommend_profile` compares it with the memory there is and says what is
   missing. It does not say which families were trained, because that would give a hidden run away.
6. Proxmox VE before 9 fails its check. `VM.GuestAgent.Audit`, which the engine's role needs, came with that version. A
   later version that was not tested is still no failure.
7. Each row of the contract says whether a student's assistant has it. `adlab assistant serve --student` offers those
   rows only, and for that client the others do not exist. Now there is one, the briefing: the contract the student got
   with the access, from the file that was written for them, and nothing else of the run.

## Consequences

- (+) Nothing has to be cleaned up, and an approval can never outlive what it was given for.
- (+) One installation gives the same plan the same id, whoever asks.
- (−) The id changes with every version of adlab, with any change of the installation file, and when another run was
  made in between.
- (−) `create_plan` asks the host and the gateway each time. If one does not answer, it takes as long as `adlab doctor`.
- (−) The two identities are a choice of whoever starts the server. Somebody who owns the controller can read its files.
