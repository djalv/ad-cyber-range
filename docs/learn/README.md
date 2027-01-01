# Study texts

Textbook-style material that teaches the concepts a scenario family relies on, for students and
for anyone the maintainer shares the platform with. Each text is written in English, explains
concepts and defenses in a deliberate order, and closes every chapter with a summary and review
questions (answers in an appendix).

| Text | Family | PDF | Sources |
|---|---|---|---|
| *Active Directory Fundamentals: Identity, Kerberos and Service Accounts* | AD-01 Cerberus | [`AD-Fundamentals-Cerberus.pdf`](./AD-Fundamentals-Cerberus.pdf) | [`ad-01-cerberus/`](./ad-01-cerberus/) |
| *Local Administration in a Domain: Local Identities, Access Tokens and Windows LAPS* | AD-03 Echo | [`AD-Local-Administration-Echo.pdf`](./AD-Local-Administration-Echo.pdf) | [`ad-03-echo/`](./ad-03-echo/) |
| *File Services and Authorization: Shares, Permissions and Effective Access* | AD-04 Archive | [`AD-File-Services-Archive.pdf`](./AD-File-Services-Archive.pdf) | [`ad-04-archive/`](./ad-04-archive/) |
| *Account Lifecycle and Password Policy: Owners, States and Rules* | AD-05 Sentinel | [`AD-Account-Lifecycle-Sentinel.pdf`](./AD-Account-Lifecycle-Sentinel.pdf) | [`ad-05-sentinel/`](./ad-05-sentinel/) |
| *Directory Permissions and Delegated Administration: Rights, Scope and Work* | AD-06 Locksmith | [`AD-Directory-Permissions-Locksmith.pdf`](./AD-Directory-Permissions-Locksmith.pdf) | [`ad-06-locksmith/`](./ad-06-locksmith/) |
| *Pre-Authentication in Kerberos: Proof, Keys and Exceptions* | AD-02 Ghost | [`AD-Kerberos-Preauthentication-Ghost.pdf`](./AD-Kerberos-Preauthentication-Ghost.pdf) | [`ad-02-ghost/`](./ad-02-ghost/) |
| *Windows Services and Local Privilege: Identities, Permissions and Boundaries* | AD-07 Legacy | [`AD-Windows-Services-Legacy.pdf`](./AD-Windows-Services-Legacy.pdf) | [`ad-07-legacy/`](./ad-07-legacy/) |
| *Stored Credentials and Data Protection: Profiles, Keys and Exposure* | AD-08 Vault | [`AD-Stored-Credentials-Vault.pdf`](./AD-Stored-Credentials-Vault.pdf) | [`ad-08-vault/`](./ad-08-vault/) |

Every other family gets its text in the [daily plan](../planning/), **before its lab is built**. The
text's day starts with the family's public design (`family.yaml`, the briefing and the engagement
contract), which the text describes and the lab then implements. The AD-01 text is the foundation:
the later ones assume it and teach what their family adds.

## What a study text never contains

A study text prepares a student for an engagement; it does not do the engagement for them. In
line with [`AGENTS.md`](../../AGENTS.md) and [`docs/evaluation.md`](../evaluation.md), it never:

- names the identity, object or configuration that the exercise variant makes vulnerable, or says
  what the `default` variant changes;
- gives commands, tools or step-by-step procedures for exploiting the condition;
- describes the path to the target artifact or any part of the instructor manifest.

It describes the laboratory only through what is already public: the briefing, the engagement
contract, `family.yaml` and the secure baseline built by the public roles. A text written before
its lab describes the design, never a run. A remediation is
explained in general terms (Chapter 15 of the AD-01 text), not as the answer to a particular run.

## Layout of a text's sources

```text
ad-01-cerberus/
├── book.yaml   # the cover's title, subtitle and edition, and the PDF's name
├── chapters/   # Markdown, read in file-name order (NN-name.md)
└── figures/    # SVG figures, inlined at build time
```

The print layout, `tools/textbook/style.css`, is the same for every text.

- A chapter is a level-1 heading with `{#id data-label="Chapter N"}`; a part opener is a
  `<section class="part-page">` holding an `<h1 class="part">`. Sections are level-2 headings
  numbered by hand (`## 9.5 The three exchanges`), so cross-references stay stable.
- A blockquote that opens with **Definition.**, **Key point.**, **In the lab.**, **Caution.**,
  **Note.** or **Example.** becomes a styled box. Two boxes must not be adjacent: Markdown merges
  consecutive blockquotes into one, so put a sentence between them.
- A paragraph holding only an SVG image becomes a figure; the alt text is its caption and starts
  with `Figure N.M —`.
- Use characters the Noto fonts cover (no arrows such as `→`): a missing glyph pulls in a
  fallback font and grows the file.

## Building

```bash
make textbook        # every text; one: python -m tools.textbook.build docs/learn/ad-01-cerberus
```

It needs the `tools` extra (`make setup`) and Chromium or Chrome on `PATH`. The fonts are Noto
Serif, Noto Sans and Noto Sans Mono; without them the browser substitutes others and the page
count changes. Commit the regenerated PDF with the source change. It must stay under the 1 MiB
limit of the pre-commit hook `check-added-large-files`; `tests/tools/test_textbook.py` checks it.
