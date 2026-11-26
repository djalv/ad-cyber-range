# Contributing

Thanks for contributing to **AD Cyber Range**. The project ships in small increments, through
**small pull requests** that get an independent review.

## Workflow

1. Open (or pick up) an issue that describes the change.
2. Branch off `main`: `git switch -c feat/<short-description>`.
3. Commit in small steps using [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `build:`, `ci:`, `chore:`).
4. Make sure the quality gate passes locally: `make lint validate test`.
5. Open a PR with the template: context, decision and how you verified it.
6. Merge with squash or rebase once the required checks pass. `main` is protected: no direct
   pushes, no force pushes, and the branch must be up to date. The required checks are the CI
   jobs plus `iac-validate gate` and `schema-validate gate`; those two workflows run on every
   PR and skip the jobs whose paths did not change.
7. Every change gets **two reviews**:
   - **Security and isolation**: does the change keep the containment gates intact?
   - **Teaching quality** (scenarios): do the family's invariants still hold?

## Development setup

```bash
make setup      # virtualenv, the CLI in editable mode and pre-commit hooks
make format     # apply automatic fixes and format the code
make lint       # strict ruff, mypy --strict, architecture contracts, yamllint, ansible-lint
make validate   # validate scenario manifests against schemas/scenario.schema.json
make test       # tests with a 90% coverage floor
make plan       # regenerate the planning workbook from tools/planning/plan.py
make plan-sync  # list plan issues that drifted from the plan (APPLY=1 updates them)
make spec       # rebuild the specification PDF
```

The plan, its GitHub issues and project, and the specification are generated: change their
sources in `tools/`, never the outputs by hand ([tools/README.md](./tools/README.md)).

Requirements: Python ≥ 3.11. To check infrastructure code locally you also need `terraform`,
`ansible-lint` and `packer`; `make lint` skips any of them that is missing, and CI runs them
all, so a PR made without them can still be reviewed.

## Standards

- **Code**: follow [`docs/engineering/coding-standards.md`](./docs/engineering/coding-standards.md)
  (layers, naming, Google docstrings, comments, types, errors, tests). CI rejects violations of
  the strict ruff rule set, `mypy --strict`, the architecture contracts, coverage below 90%,
  ansible-lint (production profile), ShellCheck and PSScriptAnalyzer.
- **Infrastructure code**: Terraform `fmt` and `validate` with the standard module layout;
  idempotent Ansible; **pinned** versions of providers, collections and images.
- **Scenarios**: every manifest validates against the JSON Schema and passes gates G0–G6. New
  scenarios stay `status: experimental` until a human pilot run.
- **Decisions**: every architectural decision gets a short [ADR](./docs/adr/).
- **Language**: everything in the repository is written in English.

## Scenario roles

Intentionally weak configuration may only live in `ansible/roles/scenario_*`, and each such role
needs a `README.md`, a hardened variant and a G5 gate. Reusable roles and the whole control
plane are secure by default. The full convention, which also guides AI assistants and analysis
tools, is in [AGENTS.md](./AGENTS.md).

## Proposing a scenario

1. Use the **"Scenario proposal"** issue template.
2. Add `scenarios/AD-XX-<codename>/` with a `manifest.yaml` (start from
   [`scenarios/_template/`](./scenarios/_template/)) and a public `briefing.md`.
3. The **instructor manifest** (rubric, answer key, revealing seed) never goes into the
   repository; see [`docs/evaluation.md`](./docs/evaluation.md).
4. Register the family in [`scenarios/catalog.yaml`](./scenarios/catalog.yaml) and
   [`docs/catalog.md`](./docs/catalog.md).

## Never commit

- Secrets, Terraform state, issued VPN profiles, inventories with passwords, filled-in
  `*.tfvars`.
- ISOs, Windows images or license keys.
- Evidence from real exercises, in the repository or in public issues and PRs.
- Private certification exam material.

See also the [security policy](./SECURITY.md) and the [Code of Conduct](./CODE_OF_CONDUCT.md).
