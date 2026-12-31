# ADR 0045 — An engagement ends by itself, and what it was is not told before that

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

ADR-0021 gave every family a contract with a window, and an explicit end. Until now nothing ended an engagement:
`adlab status` counted the time and the operator had to act. The controller can be off when the window closes (EG-01).
In self-study the operator is also the student, so what the commands print matters: in Blind and Exam modes nobody
may learn the family, the variant or the seed (EG-02), yet the variant had to be typed, and the contracts of AD-01 and
AD-03 name their own theme.

## Considered alternatives

- **A process that waits.** It dies with the controller, or with the terminal.
- **A transient timer (`systemd-run --on-active`).** Simple, but it is gone after a restart, which is the case that
  matters.
- **Let the gateway end it**, with a schedule on its rule. It would close on time even without the controller, but a
  rule per run changes the containment policy, which is applied by an approved plan (ADR-0036).
- **One contract for every mode, without the theme.** The modes that teach a theme would lose the client's real words.
- **Deploy the safe variant in Blind mode unless told otherwise.** The student would look for hours for something
  that is not there, and `adlab status` could not say so.

## Decision

1. The first `adlab vpn export` of a run starts its window and writes its contract, `engagement.md`: the client, the
   questions, the machines and networks with their addresses, and the end. Another key does not move the end.
2. Before the access opens, the end is set as a systemd timer on the controller's disk. If it cannot be set, nothing
   opens. A timer whose time passed while the controller was off rings when it is back, and the command is repeated
   every minute until the gateway confirms that the student is out.
3. `adlab finish` does the same by hand. It moves the run to FINISHED only after the gateway has confirmed. Doing it
   twice changes nothing.
4. A family has a second set of client words, `blind`, for the modes that hide it. It gives the same situation and
   its own questions, without the theme. A family without them is not deployed in those modes.
5. In those modes a variant that nobody chose is drawn among the family's exercises, and no command says which one.
   In the others it is still `hardened`: choosing a mode that hides the answer is what asks for an exercise.
6. The answer key (family, variant, seed and the identifiers of the target documents) goes into `instructor.age` when
   the machines answer, encrypted with a second age key. It holds no password, and it stays after the run is
   destroyed, because a report may be reviewed later.

## Consequences

- (+) An engagement always ends, and nobody has to remember it.
- (+) Whoever opens a run's sealed files to repair something does not come across the answers.
- (−) While the controller is off, a student who is in stays in until it returns. The containment does not depend on
  it: the gateway's rules keep the lab closed to everything else (ADR-0012).
- (−) `run.json`, which only root on the controller reads, still names the family, the variant and the seed: the
  engine needs them. Blind mode protects from finding out by accident, not from looking.
- (−) Both keys are on the controller. In self-study they belong to the same person.
- (−) Every new family needs its `blind` words, and a test looks for its name and codename in them.
