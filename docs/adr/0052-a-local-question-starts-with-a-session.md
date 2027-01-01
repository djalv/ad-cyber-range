# ADR 0052 — A question about one computer starts with a session on it

- **Status:** Accepted
- **Date:** 2027-01-01
- **Deciders:** Platform maintainer

## Context

ADR-0035 gives every student the same starting point: the account `assessor`, which belongs to no department and can read
the directory. AD-07 asks what somebody with an ordinary account can do *on a server*. Windows does not answer that from
the network: by default, whoever is not logged on locally may not even read how a service is configured.

## Considered alternatives

- **Let the student find a way in.** The exercise would begin with another subject, and a student who fails at it never
  reaches the one they came for.
- **A session on the workstation.** It is nearer to an ordinary user's day, but the services in question run on the
  server, and nothing about them can be read from `ws01`.
- **A remote command session.** It is simpler to use than a desktop. It is a logon from the network, so the same
  questions are refused.
- **Remote Desktop on the server, for `assessor` (chosen).** The staff of one department has it too, which is the reason
  why the question matters to the client.

## Decision

1. In a family whose question is about one computer, the client gives `assessor` an ordinary session on it, through Remote
   Desktop. AD-07 is the first.
2. The right is local to that computer and has no administrative part. In the directory the account stays as ADR-0035 left
   it: its only group is `SG-EXTERNAL`.
3. The family's baseline gives it, in every variant. What a variant changes is never the way in.
4. The briefing, the contract and the study text name it and say that it is not a finding.

## Consequences

- (+) The window goes to the subject of the family.
- (+) Gate G3 stays as it is, because it reads the groups of the directory.
- (−) The starting point is no longer the same in every family. The contract says which one it is.
- (−) AD-07's own gate has to check that the session opens, and that the account is no administrator there.
