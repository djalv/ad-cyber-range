# Training

How a student runs a scenario as a timed engagement and records it. The template is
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
| **Exam** | The same as Blind, with a deadline for the report |
| **Red Team** | The context and the goal, the business objectives first |

For a first run, **Guided** is the right mode: you know the theme and can focus on method,
evidence and the report rather than on guessing the topic.

## Running a session

1. The operator brings the run up (`adlab deploy <id>`), runs the G2 checklist and closes
   `ADMIN_PATH`. The student reaches the run only through the WireGuard `student` peer.
2. Restore the student station to a clean snapshot and connect through the VPN.
3. Read the contract that `adlab vpn export` writes, `engagement.md`: it has the questions, the scope with its addresses,
   the limits and how you are graded. In Guided mode, read `scenarios/<id>/briefing.md` too. Do not read the scenario role
   until the engagement ends.
4. Copy the report's template into a git-ignored working directory for the run, and fill it in as you go: the scope
   register before the first step, the asset register and the evidence ledger from then on.

   ```sh
   mkdir -p evidence/<run_id>
   cp docs/templates/report.md evidence/<run_id>/
   ```

5. Respect the scope, the prohibited actions and the time window in the contract. The
   containment rules block out-of-scope routes regardless of the timer.
6. When the window closes, or you finish, write the rest of the report. The operator hands it in with
   `adlab report <run id> report.md`, and the lab says which of its facts hold. Then assess yourself against the 100-point
   rubric in `docs/evaluation.md`.
7. The operator brings the run down (`adlab destroy <run id>`). Turn every platform friction you hit into
   a GitHub issue — how hard it felt is data.

## The artifacts

One file, [`docs/templates/report.md`](../templates/report.md), has them all. `adlab report` reads the part between the two
lines of `---`:

| Section | What it is |
|---|---|
| `scope` | The machines and networks you may touch, copied from your contract |
| `assets` | The machines, accounts, groups, shares and policies you come across, as you saw them |
| `evidence` | One entry for each piece of evidence: when, where, as whom, and what it shows |
| `answers`, `findings` | The client's questions, and what the client should change |

**Sanitization is a rule, not a courtesy:** passwords, hashes, tickets, tokens and keys never
appear in captures, in the ledger or in the report. Reference a sanitized file instead.
