# Instructions for GitHub Copilot

The full context is in [`AGENTS.md`](../AGENTS.md). In short:

- This repository is an engineering platform (the `adlab` Python CLI, Packer, Terraform,
  Ansible) that builds **disposable** Active Directory labs for authorized identity-security
  training. Every target is a VM the repository creates, on an isolated network behind a
  default-deny firewall with no Internet egress; data and organizations are fictitious.
- **Intentional** weak configuration exists only in `ansible/roles/scenario_*`, always with a
  hardened variant and a G5 gate. Reusable roles and the whole control plane (`src/adlab/`,
  `terraform/`, `networking/`, `packer/`) must be secure; flaws there are real findings.
- Out of scope: exploits and payloads, real targets or credentials, scanning outside the lab,
  evasion of real defenses, instructor answer keys, secrets and Terraform state.
- Never weaken: `egress: deny`, `synthetic_only: true`, fail-closed behavior, gates before
  access, destroy by ownership tag.
- Coding rules: [`docs/engineering/coding-standards.md`](../docs/engineering/coding-standards.md).
  In short:
  - layers `cli` → `service` → adapters → domain → `models` (CI enforces them);
  - one responsibility per function, names from the glossary;
  - Google docstrings; comments that explain why;
  - `mypy --strict`; errors are `AdlabError` subclasses;
  - a test for every new behavior.
- Everything is written in English; Conventional Commits; run `make lint validate test` before
  calling a change done.
