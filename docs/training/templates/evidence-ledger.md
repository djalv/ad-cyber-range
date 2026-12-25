# Evidence ledger — run `<run_id>`

One line per piece of evidence, in the order you collect it. Every entry points to a **sanitized**
file in this run's git-ignored working directory. The fields match `docs/evaluation.md`.

| # | run_id | Date/time (UTC) | Host (fictitious) | Observed identity | Description | Sanitized file |
|---|---|---|---|---|---|---|
| 1 | `<run_id>` | | | | | `evidence/<run_id>/...` |
| 2 | | | | | | |
| 3 | | | | | | |

## The sanitization rule

Passwords, hashes, tickets, tokens and keys **never** appear — not in a capture, not in a
filename, not in this ledger, not in the report. If a tool's output contains one:

- redact it in the saved file (keep enough to prove the step, e.g. the account name and that a
  credential was recovered, never the credential itself), and
- describe the result in words ("recovered the account's password offline"), referencing the
  sanitized file.

A single leaked secret in evidence is a documentation failure under the rubric.
