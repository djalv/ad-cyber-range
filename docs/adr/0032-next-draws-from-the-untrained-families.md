# ADR 0032 — `adlab next` draws from the untrained families

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

The specification (§4.1) asks for a command that switches to the next exercise. It must not destroy an
active session without authorization, nor start an exercise that does not fit. It does not say how the
next one is chosen, and in the blind and exam modes the choice is itself a secret: in a homelab the
operator is often the student, and the catalog, with every family's theme, is public.

## Considered alternatives

- **Always the next one in the catalog's order.** Whoever trained AD-01 yesterday would know today's
  theme before the briefing.
- **Always at random.** It loses the order the curriculum was written in, which the guided mode wants.
- **A prompt that asks before destroying.** A script cannot answer it, and a person answers it by habit.

## Decision

1. A family can be next when its status is `experimental` or `validated`, its lab is written and has the
   chosen variant, it fits the installation, and no student has entered a run of it here. The run
   registry already knows that: the state ACTIVE is in the run's history.
2. In the guided mode the first of them in the catalog is next. In the modes that hide the family, it is
   drawn at random among all of them.
3. Only a FINISHED run is destroyed without being asked. For any other state the operator names the run:
   `adlab next --destroy RUN_ID`. A name that is not the active run's stops everything.
4. The next family is chosen, and found to fit, **before** the old run is destroyed.
5. In the modes that hide the family, no message says which phase failed or why, because the names of
   the phases and machines give the theme away. The log does, and `adlab logs --reveal` opens it.

## Consequences

- (+) One command takes an installation from one blind exercise to the next, and a script can run it.
- (−) With few families built, a draw hides little: with one left, nothing.
- (−) An operator who repairs a blind run has to see its family. The option's name says so.
