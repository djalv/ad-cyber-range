# ADR 0025 — Exercise variants live in the repository

- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** Platform maintainer

## Context

AGENTS.md's model expects a family's risk condition in a `scenario_*` role: reusable roles stay
secure by default, the weak configuration is confined to the lab, and a hardened variant plus the
G5 gate prove the fix. AD-01 implemented the opposite: `scenario_ad01` shipped no condition and
loaded it from `ADLAB_PRIVATE_DIR` on the controller, so that the answer key never entered the
repository. An operator cloning the repository found templates and no runnable exercise (#107),
and the maintainer's filled variant existed on a single controller.

The specification (§8.1) already concedes that in self-study nothing stops the homelab's
administrator from reading the repository: hiding the condition protects only against
accidental spoilers. Public lab projects the platform follows (GOAD, Ludus) publish their weak
configurations with their infrastructure.

## Considered alternatives

- **Keep every variant private (the AD-01 status quo).** The strongest protection against
  spoilers, but no operator gets a runnable exercise, reviewers and SAST tools cannot check that
  the condition is confined to the lab, and every controller needs its own copy.
- **Commit only the hardened variant.** Still no runnable exercise; solves nothing.
- **Commit the variants, with an optional private override (chosen).**

## Decision

1. Every family's explorable variants are committed under
   `ansible/roles/scenario_<family>/tasks/<variant>.yml` and selected with
   `-e adlab_variant=<variant>`. `hardened` is the default, so a bare checkout configures the
   safe lab. AD-01 ships `default.yml` (the condition) and `hardened.yml` (a no-op).
2. A per-run secret never enters the repository. A variant draws it per run and records it in
   the run's directory on the controller (ADR-0021); it is never derived from the public `seed`.
3. The instructor manifest keeps what is per run and private: the target identifier, the run's
   secrets and the grading criteria.
4. An operator may still hide a condition for a course: a file at
   `ADLAB_PRIVATE_DIR/<FAMILY>/<variant>.yml` on the controller wins over the committed variant
   when it exists. It is never committed.
5. The briefing, the engagement contract and the study text stay silent about the condition;
   the role's `README.md` states it at a high level, and the briefing tells the student not to
   read it before the engagement ends.

## Consequences

- (+) Any operator who clones the repository can run the exercise; reviews and SAST tools can
  verify the confinement and the hardened variant.
- (−) A self-study student who reads a `scenario_*` role has the answer. The briefing names the
  role and asks them not to read it; a course hides the condition with the private override.
- The specification (§8.1, §15) and ADR-0021 keep the words "private manifest": they now refer to
  the per-run values only.
- G5 checks the committed variants' invariants, so its checks can be public.
