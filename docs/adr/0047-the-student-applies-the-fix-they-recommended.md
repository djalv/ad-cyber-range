# ADR 0047 — The student applies the fix they recommended, and the lab checks it

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

ADR-0021 ends an engagement the way real ones often end: the client asks the assessor to apply the fix and to show that
nothing else broke. The student needs an administrative account for it, and the access has to reopen on a run whose
boundary was last tried before the engagement. A fix can be right in more than one way, and it can also remove the
exposure by breaking what the company uses.

## Considered alternatives

- **Give the student the controller's own passwords.** Nothing to create, and nothing to take back either.
- **Make the account when the run is deployed.** It would be in the directory during the engagement, for anybody to find.
- **Judge the fix with the family's own gate, as if the run were the `hardened` variant.** It would refuse every fix
  that is not ours: a disabled account, for instance, is still there.
- **Look for the object the variant added.** Renaming it would pass.
- **Destroy the run at the end of the retest.** A verdict nobody could reach, or a fix that needs another try, would be
  lost with it.

## Decision

1. `adlab remediate` moves a `FINISHED` run to `REMEDIATING`. It needs an accepted report: what is fixed is what the
   report recommends.
2. Before anything opens, gate G2 tries the boundary again from the student's segment. If it leaks, the run is
   `QUARANTINED` and powered off. If nobody could tell, the access stays closed.
3. The run's domain gets `adm-assessor`, a member of Domain Admins with a password of its own. The account expires in
   the directory 15 minutes after the window, so taking it back does not depend on reaching the domain controller.
4. The window lasts 45 minutes in every family, and the same timer as the engagement's closes it. Another key, or a
   retest, does not move its end: within it the student may correct the fix and test it again.
5. `adlab retest` shuts the student out first, deletes the account, and then asks the run two things. The family's own
   `retest_adNN` playbook says whether the **exposure** is gone, whatever the object is called now, and gate G4 says
   whether the services still work. Every line has to pass.
6. A new password on an account that should not exist is `UNKNOWN`: the lab cannot tell whether a person can guess it.
7. The result goes to `facts.json`, next to the facts of the report, and it is not a score. The report cannot change any
   more. From `REMEDIATING` a run can only be destroyed, and the operator does it with `adlab destroy`.

## Consequences

- (+) A fix that takes the application down fails, as it would with a client (EG-06).
- (+) The credential dies with the window even if the fix broke the domain.
- (−) `adm-assessor` administers the whole domain. A student could leave another administrator behind; it is of no use,
  because the access closes and the run is destroyed.
- (−) Each family has to write its retest, next to its gate. The tests ask for it.
- (−) The retest does not restart the machines: a service that would not come back after a restart passes.
