# Acceptance evidence

Records of gate runs against the lab's **permanent infrastructure** (the gateway, the host, the
controller), one file per run: `YYYY-MM-DD-<gate>-<subject>.md`. The gates are defined in
[acceptance-gates.md](../acceptance-gates.md).

A record states the gate and its result, what was tested and from where, what was observed and
the version of the policy or code under test. It holds no secret: no keys, tokens, passwords or
password hashes, and no configuration backups.

Evidence of a training run (a scenario's gates, a student's work) does not belong here: it goes
to the git-ignored `runs/` and `evidence/` directories ([evaluation.md](../evaluation.md)).

[M1.md](./M1.md) puts them together: what the first release still needs.
[M1-AB.md](./M1-AB.md) does the same for the optional AI assistant.
[review-calibration.md](./review-calibration.md) says how far the AI reviewer can be trusted: not yet.

| Date | Gate | Subject | Result |
|---|---|---|---|
| 2026-11-28 | G2 | [The lab's default-deny policy (day 9)](./2026-11-28-g2-day09-default-deny.md) | PASS |
| 2026-11-28 | N-01 | [The WireGuard tunnel and its two peers (day 10)](./2026-11-28-n01-day10-wireguard.md) | PASS |
| 2026-11-28 | G2 | [Retest after the week's changes (day 11)](./2026-11-28-g2-day11-retest.md) | PASS |
| 2026-12-21 | G2/G3/G4/G6 | [AD-01 manual pilot (day 27)](./AD-01-manual-pilot.md) | PASS |
| 2026-12-27 | G2 | [The automated probes (day 37)](./2026-12-27-g2-day37-automated-probes.md) | FAIL: unused lab addresses are routed to the WAN |
| 2026-12-27 | — | [A new gateway from the official image (day 51)](./2026-12-27-gateway-from-image.md) | PASS |
| 2026-12-28 | G0–G5, N-01, N-02 | [AD-01 deployed, opened and destroyed by the engine (days 38 and 40)](./2026-12-28-ad01-by-the-engine.md) | PASS; kill switch not tested |
| 2026-12-29 | G0–G5 | [AD-03 deployed in both variants (day 42)](./2026-12-29-ad03-both-variants.md) | PASS after resumed deployments; not solved by anybody yet |
| 2026-12-29 | — | [The gateway's policy as a transaction (day 52)](./2026-12-29-gateway-policy-transaction.md) | PASS, rehearsal |
| 2027-01-01 | G0–G5 | [AD-04 deployed in both variants (day 70)](./2027-01-01-ad04-both-variants.md) | PASS; not solved by anybody yet |
