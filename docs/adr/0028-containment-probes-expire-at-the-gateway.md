# ADR 0028 — Containment is tested with packets that expire at the gateway

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

Gate G2 was proven by hand until now ([evidence](../acceptance/README.md)): two diskless probes driven
over their serial consoles, and one command per destination. Plan day 37 automates it, for every
deployment. Three problems had to be solved:

- **A silence has many causes.** A connection that times out was blocked, or the destination was
  off, or it does not exist, or the probe is broken.
- **The Internet has no destination that is ours** (ADR-0011), and a failed test would send the
  lab's traffic to somebody else's machine.
- **Windows VMs are the wrong instrument.** The boundary has to be tested before the first
  vulnerable machine exists.

## Considered alternatives

- **A listener of our own at each destination** (a "canary"). It answers only for the places where
  one is installed, and it has to be alive for its silence to mean something.
- **Reading the policy through the OPNsense API.** It shows what was configured, not what the
  packets do, and the engine's API user has no right to it (ADR-0029).
- **The QEMU guest agent, to drive the probes.** The Terraform token would need the right to run
  commands inside every guest (refused in ADR-0026).
- **Packets with a time to live of one, sent from a probe on the segment (chosen).**

## Decision

1. A probe is a clone of the Linux probe template (512 MB) on `.250` of a segment. It belongs to the
   run: the same Terraform stack creates it, with a state of its own in the run's directory, and it
   carries the run's tag. It is destroyed as soon as it has answered, and `adlab destroy` removes one
   that a killed engine left.
2. Every packet it sends has a time to live of one. The gateway filters a packet first and only then
   finds that it expired. If the policy lets it through, the gateway reports the expiry; if the policy
   drops it, nothing comes back. **An answer means the way is open, whatever is at the other end**, and
   no packet of the test ever leaves the gateway.
3. The allowed paths are tried in the same way, at the same moment. If one of them is silent, the
   probe is not to be trusted, and every silence it reported becomes UNKNOWN.
4. The machines a run must never reach are listed in the installation file (`network.protected`).
   The gate also tries the gateway's own services, an address of the lab's range that belongs to no
   segment, and the Internet (TEST-NET-3), by TCP, UDP and ping. It looks for IPv6 routers on the
   segment and for an address or a network card on the hypervisor's lab bridge.
5. The gate runs twice: from every segment of the run before its first VM is created, and from the
   first segment, the client's, with the other gates.
6. **A way that is open quarantines the run.** Its VMs are powered off, and it can only be
   destroyed. A test that could not be done (ADMIN_PATH closed, a probe that did not boot) fails the
   run instead: it stays closed in the same way, and `--resume` tries again. The plan asked to
   quarantine on UNKNOWN too. That would throw away a 40-minute deployment because of a closed
   ADMIN_PATH, when nothing was found open. If a test breaks after one probe found an open way, that
   way still counts and the run is quarantined.

## Consequences

- (+) A verdict does not depend on what is alive outside the lab, and nothing is scanned.
- (+) A wrong policy is found in about a minute, before a vulnerable machine exists.
- (+) No new privilege: SSH through ADMIN_PATH, and a key that lives as long as the probe.
- (−) Each deployment takes about two minutes more, and 512 MB for a moment on a host that may be
  almost full.
- (−) It is a sample. A rule that opens one port nobody tries goes unseen: nothing compares
  the loaded policy with `policy.php` yet.
- (−) It depends on the gateway answering expired packets. If OPNsense ever stops doing it, the
  allowed paths fall silent and the gate blocks, which is the safe side.

## Update — 2026-12-29 (plan day 52)

`adlab gateway --plan` compares the loaded rules with the policy, in their order
([ADR-0036](./0036-the-gateways-policy-is-a-transaction.md)). The probes stay: they test what the rules do,
not what they say.
