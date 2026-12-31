# Evaluation, observability and evidence

## Training modes

The same scenario can be run with different levels of disclosure **without changing the
topology**:

| Mode | What the student learns up front |
|---|---|
| **Guided** | The technical theme and references |
| **Standard** | The context and the goal |
| **Blind** | Neither the theme nor where the weak configuration is |
| **Exam** | The same as Blind. The report is due 24 hours after the engagement, and the first one counts |
| **Red Team** | The context and the goal, with the business objectives and the operational discipline first |
| **Purple Team** | Events and countermeasures can be studied (shared telemetry). Not open yet: it needs AD-30 |

`src/adlab/engine/disclosure.py` is that table as the commands read it
([ADR-0049](./adr/0049-one-table-says-what-each-mode-tells.md)). Whatever the mode, the contract of the run is its briefing:
the questions, the scope, the starting point, what is prohibited, the limits on logons, when to stop, how the report is
graded and what is kept.

Only in Guided mode does the student also get the family's `briefing.md`, which names the theme. In Blind and Exam the
contract has its own words (`blind` in `engagement.yaml`), and a variant nobody chose is drawn without saying which
([ADR-0045](./adr/0045-an-engagement-ends-by-itself.md)).

In those modes the operator sees only the instance's public identifier; a separate
service keeps the **instructor manifest**.

## Rubric (100 points)

| Dimension | Points | What good performance looks like |
|---|---|---|
| Objectives | 30 | The specific objective is proven, within scope |
| Reconnaissance | 15 | A consistent inventory and well-founded hypotheses |
| Validation | 15 | Observation, hypothesis and proof are kept apart |
| Documentation | 15 | Traceable, relevant and sanitized evidence |
| Impact | 10 | The finding is tied to the boundary and to the business |
| Operational discipline | 10 | Limits are respected and availability is preserved |
| Efficiency | 5 | The investigation is prioritized without losing rigor |

Running a tool earns no points by itself. The system can verify objective markers, but the
quality of the reasoning, the impact assessment and the clarity of the report need **human
review**. A serious scope violation voids the session regardless of the score.

## Engagement mode (ADR-0021)

There are no flags. Each run delivers a contract from a fictitious client (`engagement.yaml`)
with the client's questions, the scope, a time window and the prohibited actions. The
engagement ends with `adlab finish` or when the window closes; "could not be proven in the
window" is a valid answer when the attempts are documented.

The student writes the report from [the template](./templates/report.md). The lab compares it with what it saw
([ADR-0046](./adr/0046-the-run-answers-and-the-report-is-only-compared.md)) and writes `runs/<id>/facts.json`:

| Dimension | Objective input from the lab | Human or AI judgment |
|---|---|---|
| Objectives | The cited target-artifact identifier is valid, and an audit event confirms the access | Does the answer address the client's question? |
| Reconnaissance | The entries of the asset register, and the machines and objects of the findings, exist in the run | Quality of the hypotheses |
| Validation | False positives: findings that match a legitimate distractor | Observation vs. hypothesis vs. proof |
| Documentation | The report is complete in the structured template | Clarity and sanitization |
| Impact | — | Connection to the business |
| Operational discipline | The scope register is the contract's scope; out-of-scope attempts (firewall log); G4 still passing at the end | — |
| Efficiency | Time used vs. the window | Prioritization |

A fact is PASS, FAIL, UNKNOWN when nobody could tell, or WARN when only a person can judge it: a report that cites no
document may be the right answer to a hardened variant. UNKNOWN and WARN are not points against the student.

After the report, `adlab remediate` lets the student back in to apply the fix they recommended, and `adlab retest`
checks that the exposure is gone and that the services still work
([ADR-0047](./adr/0047-the-student-applies-the-fix-they-recommended.md)). It is optional and it is not scored.

## AI-assisted review (ADR-0022)

`adlab review <run>` exists only after `finish`. A separate reviewer identity receives the
report, the anchored rubric, the instructor manifest and `facts.json`, and returns
`review.json` with a score and a justification per dimension. The lab's facts take precedence,
the score is advisory and the final call is human. The simulated debrief, in which the AI plays
the client's executive, is optional. Calibrate against at least three hand-graded reports
before trusting the scores.

## Public versus private

| Artifact | Where it lives |
|---|---|
| Public briefing and client contract (context, scope, objective) | `scenarios/AD-XX-*/` in the repository |
| Exercise variants: each family's deliberate weak configuration and its hardened counterpart | `ansible/roles/scenario_*/tasks/<variant>.yml` in the repository (ADR-0025); a course may override a variant from the controller's `ADLAB_PRIVATE_DIR` |
| Instructor manifest (this run's secrets and target identifier, the grading criteria, a revealing seed) | **Outside** the public repository, in the run's directory and a private instructor store |
| Exercise evidence | Local `evidence/` and `runs/` directories, **git-ignored**; never in public issues |

Infrastructure secrets are generated independently of the public `seed`, so reproducing a
design never means reusing operational credentials.

## Evidence and telemetry

The **scope register**, the **asset register** and the **evidence ledger** are sections of the
[report's template](./templates/report.md), and `adlab report` reads them. Each evidence entry has the date and time,
the fictitious host, the observed identity, a description and a reference to the sanitized file, which stays with the
student. **Passwords, hashes, tickets, tokens and keys never appear** in captures or in
logs meant for the student. Retention is defined in the session contract: `adlab report <run> --export <directory>` copies the
contract, the report and the facts, with the last day they may be kept.

In Purple Team mode the activity can be replayed on a hardened variant to see which events and
outcomes changed, which shows whether the recommendation actually fixes the problem without
breaking the legitimate service.
