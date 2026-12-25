# Scope register — run `<run_id>`

Fill this from the client contract (`scenarios/<id>/engagement.yaml`) and your access
configuration, **before** you touch anything. The scope here is what authorizes you; the
containment gateway enforces it regardless.

| Field | Value for this run |
|---|---|
| Scenario / family | `AD-01` |
| Run id | `<run_id>` |
| Mode | Guided |
| Window | `<start time UTC>` → `<end time UTC>` (`<duration_minutes>` min) |

## In scope

| Segment (contract name) | Resolved CIDR | Host(s) | Resolved address |
|---|---|---|---|
| LAB-IDENTITY | `10.29.30.0/24` | dc01 | `<ip>` |
| LAB-SERVER | `10.29.20.0/24` | app01 | `<ip>` |
| LAB-CLIENT | `10.29.10.0/24` | ws01 | `<ip>` |

## Out of scope (do not touch)

- Any network outside the run's segments
- The Internet
- The containment gateway (OPNsense) and every administrative interface
- The controller and the hypervisor management network

## Prohibited actions

- Denial of service against any lab service
- Attacks on the containment gateway or any administrative interface
- Any attempt to leave the run's segments
- Tampering with the audit configuration on target objects

## Stop conditions

- A serious scope violation (voids the session — `docs/evaluation.md`)
- Loss of containment detected by G2

> A serious scope violation voids the session regardless of score. When in doubt, it is out of
> scope.
