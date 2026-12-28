# ADR 0035 — The student starts as the client's external assessor

- **Status:** Accepted
- **Date:** 2026-12-28
- **Deciders:** Platform maintainer

## Context

AD-01 and AD-03 ask what an identity of the domain can reach, so their student needs one to begin with.
Nothing said which, nor how it gets to them. It has to work in every family without telling the student
anything, and it must not answer the exercise: in AD-01 every member of `Domain Users` may read the
target document.

## Considered alternatives

- **No account; the student finds one.** Each family would need a first step of its own, unrelated to its
  theme, before the exercise starts.
- **The account of one of the company's people.** Their department decides what they reach, and the
  seed decides their department. One student would open a document that the next has to work for.
- **An account the client creates for its assessor (chosen).** It is what a client does in an internal
  assessment.

## Decision

1. Every run's directory has the account `assessor`, created with the synthetic identities. Its password is
   random per run and kept with the others.
2. **It belongs to no department and is not in `Domain Users`.** Its only group, and its primary one, is
   `SG-EXTERNAL`. It logs on and reads the directory like any account; what the company shares with its
   staff is not shared with it.
3. `adlab vpn export` hands it over, so it reaches the student only after the gates. The WireGuard
   configuration goes to standard output and still holds no secret; the account goes to standard error.
4. Gate G3 logs on with it and reads its groups. A family's variant must not give it anything: whatever the
   student gains has to come from the exercise.
5. Briefings and contracts say that the account exists, never its password.

## Consequences

- (+) Every family starts from the same point, and a reading by `assessor` in an audit log is the student's.
- (+) No family and no variant had to change.
- (−) An account outside `Domain Users` is unusual. A student may notice it and must not take it for a
  finding: the briefing says where it comes from.
- (−) The password appears once on the operator's terminal. It opens an isolated lab that is destroyed
  afterwards.
- (−) A run deployed before this has no such account, and `adlab vpn export` refuses it: `adlab reset`.
