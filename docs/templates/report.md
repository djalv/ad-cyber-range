---
# The part between the two lines of --- is what `adlab report` checks. Keep the names of the fields.
# Never write a password, a hash, a ticket or a key here: the report is refused if it holds one.
schema_version: 1
run_id: lab-local-01-NNNN             # the Reference in your contract

# One answer to each question of your contract, in your own words.
answers:
  - question: Q1
    status: proven                    # proven, or not_proven
    answer: >-
      What you found out, in two or three sentences.
    evidence: [E-01]                  # needed if the answer is proven
  - question: Q2
    status: proven
    answer: >-
      What it lets somebody do, on which document of the client.
    evidence: [E-01]
    documents: [CR-000000000000]      # the reference written inside each document you reached
  - question: Q3
    status: not_proven
    answer: >-
      What you can say about it without a proof.
    attempts:                         # needed if the answer is not proven: one line each
      - What you tried, and what happened.

# What the client should change. An object that only looks wrong goes to the text below, with why.
findings:
  - id: F-01
    title: A short name for the problem
    host: dc01                        # the machine, by its name in your contract
    object: the-name-of-the-account   # the account, group, computer, share or policy
    severity: high                    # critical, high, medium or low
    impact: >-
      What it means for the client's business.
    remediation: >-
      What to change, and how to check that it worked and that nothing else broke.
    evidence: [E-01]

# What each entry shows. The files stay with you.
evidence:
  - id: E-01
    at: 2026-01-31T10:20:00Z          # in UTC
    host: app01                       # where you saw it
    identity: assessor                # the account you were using
    description: What you did, and what the machine answered.
    file: e-01.png                    # optional
---

# Summary

For the person who pays for the assessment: what is at risk, how sure you are, and what to do first.

# How it went

What you observed, what you supposed from it, and what you proved, in that order.

# What looked wrong and is not

Each object that resembles the problem, and why it is not one.

# Limits

What you did not look at, and what the window did not leave time for.
