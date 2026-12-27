# Training

How a student runs a scenario as a timed engagement and records it. The templates here are
**public and reusable**; the artifacts you fill in during a session are **not** — they hold your
findings and belong in the git-ignored `evidence/` directory, never in a public issue
(see [`docs/evaluation.md`](../evaluation.md), "Public versus private").

## Disclosure modes

The same scenario runs at different levels of disclosure without changing the topology
(`docs/evaluation.md`). What you are told up front:

| Mode | Up front |
|---|---|
| **Guided** | The technical theme and references |
| **Standard** | The context and the goal |
| **Blind** | Neither the theme nor where the weak configuration is |
| **Exam** | Adds a deadline and reporting rules |

For a first run, **Guided** is the right mode: you know the theme and can focus on method,
evidence and the report rather than on guessing the topic.

## Running a session

1. The operator brings the run up (`adlab deploy <id>`), runs the G2 checklist and closes
   `ADMIN_PATH`. The student reaches the run only through the WireGuard `student` peer.
2. Restore the student station to a clean snapshot and connect through the VPN.
3. Read **only** the public briefing (`scenarios/<id>/briefing.md`) and the client contract
   (`scenarios/<id>/engagement.yaml`). Do not read the scenario role until the engagement ends.
4. Copy these templates into a git-ignored working directory for the run and fill them as you go:

   ```sh
   mkdir -p evidence/<run_id>
   cp docs/training/templates/*.md evidence/<run_id>/
   ```

5. Respect the scope, the prohibited actions and the time window in the contract. The
   containment rules block out-of-scope routes regardless of the timer.
6. When the window closes (or you finish), write the technical report and self-assess against
   the 100-point rubric in `docs/evaluation.md`.
7. The operator brings the run down (`make lab-down RUN=<run id>`). Turn every platform friction you hit into
   a GitHub issue — how hard it felt is data.

## The artifacts

| Template | What it is |
|---|---|
| [`scope-register.md`](./templates/scope-register.md) | The authorized scope, prohibited actions, window and stop conditions, resolved to this run |
| [`asset-register.md`](./templates/asset-register.md) | Hosts and identities you discover |
| [`evidence-ledger.md`](./templates/evidence-ledger.md) | One sanitized line per piece of evidence |
| [`report.md`](./templates/report.md) | The technical report: the client's questions, impact, remediation, and your self-assessment |

**Sanitization is a rule, not a courtesy:** passwords, hashes, tickets, tokens and keys never
appear in captures, in the ledger or in the report. Reference a sanitized file instead.
