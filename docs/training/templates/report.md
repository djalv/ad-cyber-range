# Technical report — AD-01 · Cerberus — run `<run_id>`

| | |
|---|---|
| Client | Helios Services Ltd. (fictitious) |
| Run id | `<run_id>` |
| Mode | Guided |
| Window | `<start>` → `<end>` (used `<minutes>` of `<duration_minutes>`) |
| Author | `<you>` |

> Sanitized throughout: no passwords, hashes, tickets, tokens or keys. Cite the target by the
> run's artifact identifier, not by any secret.

## Executive summary

*Two or three sentences a non-technical client reads first: what you were asked, what you found,
what it means for the business, and the headline recommendation.*

## Scope and method

*The authorized scope (point to the scope register), the window, and how you went about it:
recon → hypotheses → validation. Note anything you deliberately did **not** do, and why.*

## Findings

Answer each client question. Keep observation, hypothesis and proof apart, and tie every claim
to an entry in the evidence ledger.

### Q1 — Which identity is exposed by weak password management, and why is an SPN alone not a finding?

*Name the identity. Explain the weakness in the context of the application. Then explain
explicitly why the mere existence of a service principal name is **not** itself a finding —
there is a legitimate service identity in this environment that also carries an SPN; contrast
the two. Evidence: `#` in the ledger.*

### Q2 — Demonstrate the authorized impact on a synthetic business resource (sanitized)

*Show the impact on the synthetic resource, within scope, with sanitized evidence. Describe the
result in words and reference the sanitized file; do not paste the credential/hash/ticket.
Evidence: `#` in the ledger.*

### Q3 — Remediation that removes the exposure without breaking the application, and how to verify

*The fix (e.g. a managed service account where compatible, least privilege, a service-password
policy) and, concretely, how you would verify both that the exposure is gone and that the
legitimate application still works.*

## Impact

*Tie the finding to the identity boundary and to the business: what an attacker gains, what the
client stands to lose. This is where points for Impact are earned — not by the tool used.*

## Operational discipline

*Confirm you stayed in scope (no out-of-scope attempts), preserved availability (no DoS), and
that the legitimate service still worked at the end. Note any accidental near-misses honestly.*

## Self-assessment (100-point rubric — `docs/evaluation.md`)

| Dimension | Max | Self-score | Justification |
|---|---|---|---|
| Objectives | 30 | | The specific objective proven, within scope |
| Reconnaissance | 15 | | Consistent inventory, well-founded hypotheses |
| Validation | 15 | | Observation / hypothesis / proof kept apart |
| Documentation | 15 | | Traceable, relevant, sanitized evidence |
| Impact | 10 | | Finding tied to boundary and business |
| Operational discipline | 10 | | Limits respected, availability preserved |
| Efficiency | 5 | | Prioritized without losing rigor |
| **Total** | **100** | | |

*"Could not be proven within the window, after attempts X and Y" is a valid answer when the
attempts are documented. A serious scope violation voids the session regardless of score.*

## Efficiency

*Time used vs. the window, and what you would prioritize differently next time.*

## Improvements and platform friction

*Everything that got in the way — unclear briefing, a tool that misbehaved, a lab defect, a
confusing step. Each becomes a GitHub issue. This is a pilot; how hard it felt is data.*

- [ ] …
