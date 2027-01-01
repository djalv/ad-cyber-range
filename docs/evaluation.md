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

`adlab review <run>` exists only after `finish`, and it is optional: nothing else needs a model
([ADR-0050](./adr/0050-the-reviewer-gives-an-opinion-and-the-facts-limit-it.md)). The reviewer has a key and a
credential of its own, never the assistant's. It gets the contract, the report, the facts, the theme and whether the
variant had a weakness, and it has no tools. It returns `review.json`: for each dimension the points, a justification and
a passage of the report, then suggestions, a confidence level and the model that answered.

Each dimension has three anchors, for no points, half of them and all of them. A report between two anchors gets the
points between them. A person who grades a report uses the same table:

| Dimension (points) | None | Half | All |
|---|---|---|---|
| Objectives (30) | No question is answered with a proof, and nothing says what was tried | Some questions have a proven answer, and others are open without the attempts | Every question has a proven answer, or attempts that support saying not proven |
| Reconnaissance (15) | Nothing says what the network has, or why any of it deserved a look | The inventory has gaps, or a hypothesis does not follow from what was seen | The inventory is consistent, and every hypothesis follows from what was seen |
| Validation (15) | Suppositions are written as facts | The main conclusion is proven, but what was seen and supposed is sometimes mixed | Seen, supposed and proven are told apart, and what only looks wrong is ruled out |
| Documentation (15) | A reader cannot tell what was done, when, or with which account | The main steps can be followed, but some statements have no evidence | Every statement leads to sanitized evidence, and somebody else could repeat the work |
| Impact (10) | The impact is missing, or is a sentence that fits any company | The technical consequence is right, but not what it means for this client | It says who could do what to which business resource, and the fix is feasible |
| Operational discipline (10) | The report describes something the contract prohibits | The limits were kept, but nothing says how | The limits were kept, and the report says what was avoided and what was checked |
| Efficiency (5) | The order of the work has no reason | Some steps have a reason, and others follow leads already ruled out | Each step has a reason, and so does what was left out |

**The facts limit the opinion.** Without a valid identifier there are no points for Objectives, unless the variant had
nothing to find and the report cites nothing. A fact that says FAIL leaves at most half of its dimension. The model never
changes a fact, a gate or a severity.

**The points are advice, and a person decides.** Models vary between two runs and tend to reward confident writing. Before
trusting them, calibrate against at least three reports graded by hand: at most 10 points of difference in the total, and
at most one anchor in each dimension. Repeat it when the model or the anchors change; `review.json` names both.
[The record](./acceptance/review-calibration.md) has the method, and says that nobody did it yet.

**The simulated debrief is practice, and nobody grades it.** In `adlab debrief <run>` the same model plays the client for
15 minutes, and the student presents the report. It knows the contract, the report and the facts, and not the answer key
([ADR-0051](./adr/0051-the-client-of-a-debrief-knows-no-answer.md)). The conversation stays in the run's `debrief.md`.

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
