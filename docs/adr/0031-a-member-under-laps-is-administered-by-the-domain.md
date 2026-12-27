# ADR 0031 — A member under Windows LAPS is administered by the domain

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

The engine configures every Windows host as its local Administrator, with a password it draws for each
one (ADR-0026). AD-03's baseline (plan day 42) turns Windows LAPS on, which exists to make such a copy
worthless: the member draws a new password, stores it in the directory and changes it again later, a
day after anybody uses it.

From that moment the engine cannot log on. The phases that follow, the gates and a resumed deployment,
which starts by asking every host for its password, would all fail.

## Considered alternatives

- **Let LAPS manage another account.** The built-in Administrator would keep a password that the policy
  does not cover, which is what the exercise teaches people to look for.
- **Turn LAPS on in the last phase.** The gates run after it, and so does everything the engine will do
  with a run that a student has used.
- **Read the managed password from the directory each time.** The engine would hold the right to read
  every password, and its copy would expire a day after its first use.
- **A local account for the platform on each member.** One more administrator that the student would
  have to be told to ignore.
- **Log on as the domain's Administrator (chosen).** It administers every member since the join, the
  run already has its password, and it appears in the student's matrix whatever the engine does.

## Decision

1. The role that turns LAPS on writes `secrets/domain-managed.yml` in the run's directory, with the
   names of the members it covers, in `adlab_domain_managed`. It writes it **before** the policy exists:
   the opposite order could leave a member that nobody can log on to.
2. The inventory works out each host's login from that list: the domain's Administrator for a host in
   it, the host's own Administrator otherwise. The list holds no secret.
3. The variables of a playbook are read when it starts, so the step that uses the new login is a phase
   of its own (`laps_member`).
4. The bootstrap playbook never tries the first password on a host in the list.

## Consequences

- (+) A run can be resumed, judged again and configured further after LAPS is on, with no more secrets.
- (+) A later family that turns LAPS on only has to write the same list.
- (−) A member whose secure channel is broken can no longer be repaired by the engine. Destroy the run.
- (−) The members' logs show logons of the domain's Administrator from the controller. They are
  over before the access opens.
