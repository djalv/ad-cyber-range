# ADR 0030 — A family checks its own exercise with a playbook

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

Gates G0 to G3 ask the same questions of every run. G4 and G5 do not: AD-01 needs a web application, a
managed account and an audited file, and AD-03 will need none of the first two. Plan day 40 has to say
where those checks live, for 32 families.

Two things make them delicate. The guided mode shows the evidence to the student, so a check that
explains itself too well gives the answer away. And a check that nobody ran must not look like one that
passed.

## Considered alternatives

- **Rules in Python for each family, over raw facts.** The engine would learn what every family is
  about, and each new scenario would change it.
- **A list of generic checks in `family.yaml`** ("this service answers", "this account exists"). It
  would grow into a language of its own, and a public file would describe the condition.
- **The checks as assertions at the end of each role.** They would run before the rest of the scenario
  exists, and only once.
- **A playbook per family that answers named checks (chosen).**

## Decision

1. Family `AD-01` has `ansible/playbooks/gate_ad01.yml`. It changes nothing, and writes for each check
   whether it passed and one line of evidence. A family without one is refused before a VM exists.
2. The playbook starts from every check unanswered. A host that is off, or a script that broke, leaves
   its checks that way, and they are UNKNOWN: they block. A gate with no check at all is UNKNOWN too.
3. **The evidence of a check that passed never says what the exercise asks.** One that failed may name
   what is missing, because the run does not open.
4. An authorized user is a real one: G4 logs on as one of the run's people and uses what they would
   use, with their own ticket. An administrator's success proves nothing about them.
5. The rules about the public documents are the engine's, the same for every family: the briefing and the
   contract hold no secret of the run nor anything shaped like one, and the contract's scope is exactly
   the run's machines and networks.
6. The target artifact's identifier is random, one for each host of each run, in the run's `secrets/`. The
   engine draws them, the role stamps its host's and G5 looks for it. A family with two artifacts needs
   two: the identifier of one server says nothing about the other.

## Consequences

- (+) A new family brings its own checks, and the engine does not change.
- (+) The same checks can be asked again when the student finishes: `adlab report` needs G4 then
  (ADR-0021).
- (−) A check is only as good as the family's author made it. Each one has to be seen failing once
  before its family is called ready.
- (−) G4 reads the target artifact once, as a user. It happens before the access opens, so the audit
  tally has to start at READY.
