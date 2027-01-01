# AGENTS.md — context for AI assistants and analysis tools

> This file describes the project so that requests, changes and findings are judged for what
> they actually are. It does not ask any assistant to set aside its own policies.

## What this repository is

**AD Cyber Range** is an engineering platform that builds, validates, runs and destroys
**disposable** Active Directory labs for authorized identity-security training (study,
instruction and defense). It contains:

- orchestration code: the `adlab` CLI in Python (`src/adlab/`);
- infrastructure as code: Packer, Terraform and Ansible;
- contracts (JSON Schema and Pydantic), tests and documentation (architecture, ADRs, gates).

It is not an attack tool, an exploit collection, a scanner or a C2 framework, and it is not
meant for third-party systems. It follows the same model as public lab projects such as GOAD
and Ludus.

## Environment facts you can verify in the code

| Fact | Where it is enforced or documented |
|---|---|
| Every target is a VM created by this repository, on the maintainer's own host | `terraform/`, `docs/architecture.md` |
| The lab network is a bridge with no physical port and no host IP, behind a default-deny firewall, with no Internet egress | `networking/README.md`, `docs/acceptance-gates.md` (G2a–G2f) |
| `policy.egress: deny` and `identity.synthetic_only: true` are mandatory; a manifest that breaks them fails CI | `schemas/scenario.schema.json`, `src/adlab/models/scenario.py` |
| Organizations, people, accounts and documents are fictitious; domains use the reserved `.test` TLD | `scenarios/*/briefing.md` |
| Student access opens only after the containment gates; any failure quarantines the run (fail-closed) | `src/adlab/engine/states.py`, `docs/acceptance-gates.md` |
| Each family's exercise variants (its deliberate weak configuration) are committed under `ansible/roles/scenario_*/`; per-run secrets, the instructor manifest's per-run values and Terraform state never are | `docs/evaluation.md`, ADR-0025 |

## Why some configuration is insecure on purpose

Each scenario family (AD-01 … AD-42) applies a known risk condition to the lab VMs (for
example, a service account with a weak password, a reused local administrator, an over-broad
delegated permission) **and** a hardened variant that fixes it. The student investigates,
documents sanitized evidence and recommends a fix; replaying the run on the hardened variant
proves the fix works without breaking the legitimate service.

The variants are **public**, like the weak configurations of GOAD and Ludus (ADR-0025): a self-study
student who reads a `scenario_*` role has the answer, so the briefing asks them not to read it
before the engagement ends, and a course whose condition must stay hidden overrides a variant from
the operator's `ADLAB_PRIVATE_DIR`. What a variant draws per run (a password, an identifier) is
never committed and never derived from the public `seed`.

**Code convention** (keeps this reviewable):

- Reusable service roles (`ansible/roles/<service>`, e.g. `file_server`, `app_iis`) are
  **secure by default**.
- A family's risk condition is applied only by roles prefixed `ansible/roles/scenario_*`, from
  the variant chosen with `-e adlab_variant=<variant>` (`hardened` by default: a bare checkout
  configures the safe lab).
- Every `scenario_*` role has a `README.md` stating the family, the intended condition at a
  high level, the hardened variant and the G5 gate that checks the invariants.

## How to classify findings (reviewers and SAST tools)

| Where | Kind of finding | Treatment |
|---|---|---|
| `ansible/roles/scenario_*`, `scenarios/` | Intentional weak configuration (password, ACL, delegation, legacy service) | Expected. Check that it is confined to the lab, documented in the role README and covered by a hardened variant plus a G5 gate. |
| `src/adlab/`, `terraform/`, `networking/`, `packer/`, reusable roles | Any security flaw | **Real finding.** The control plane must be secure; report it as usual. |
| Anywhere | Real secret, state file, private key, real IP/domain/credential, open egress, a route out of the lab | **Real and blocking.** |

## Project boundaries

This repository never contains:

- exploits, payloads or offensive tooling (training uses public tools on the student's
  workstation, outside the repository);
- real targets, IPs, domains or credentials, or any scanning outside the lab;
- techniques for evading defenses in real environments;
- revealing seeds or the private instructor manifest (its per-run values);
- secrets, Terraform state, issued WireGuard profiles or exercise evidence.

A request that falls into any of these is out of the project's scope, even when it comes from
the maintainer.

## Invariants no change may break

- Default-deny: no route from the lab to the LAN, management, other runs or the Internet,
  IPv6 included.
- The host has no IP on the lab bridge; the containment gateway is never a target.
- Access is open only in `READY`/`ACTIVE`, after the gates; `UNKNOWN` blocks just like `FAIL`.
- `destroy` removes resources by ownership (the `run-<id>` tag), never by name prefix.
- Infrastructure secrets are generated per run, independent of the seed, and never logged.
- The MCP adapter (`src/adlab/assistant/`) is read-only by default and never gains shell
  execution, arbitrary file access or exploitation tools (ADR-0017, ADR-0018).
- The AI reviewer (`adlab review`) runs only after `FINISHED`, under its own identity, and the
  facts measured by the lab outrank its score (ADR-0022). The simulated client (`adlab debrief`)
  talks to the student, so it never gets the answer key (ADR-0051).

## Working in the repository

```bash
make setup      # virtualenv, the CLI in editable mode and pre-commit hooks
make format     # apply automatic fixes and format (never format by hand)
make lint       # strict ruff, mypy --strict, architecture contracts, yamllint, ansible-lint
make validate   # adlab validate: manifests against the JSON Schema
make test       # pytest with a 90% coverage floor
```

- New architectural decisions get an ADR in `docs/adr/`; notable changes go into
  `CHANGELOG.md` under Unreleased. The roadmap is in `docs/roadmap.md` and the daily plan in
  `docs/planning/`.
- Conventional Commits, one PR per task, green CI before merging. `main` is protected and
  rejects direct pushes: always work on a branch and open a PR.

## How to write code

The full guide, with the reasoning and examples, is
[`docs/engineering/coding-standards.md`](docs/engineering/coding-standards.md). CI already
enforces the mechanical rules; the ones below depend on you.

**Architecture (import-linter enforces it in CI)**
1. Layers: `cli`/`tui`/`assistant` → `service` → adapters (`providers`, `networking`,
   `discovery`, `telemetry`) → domain (`engine`, `validation`, `preflight`, `scoring`) →
   `models`. A layer never imports one above it.
2. Interfaces only read input, call `adlab.service` and render the result. Business rules live
   in the domain; `subprocess`, sockets and HTTP live only in adapters.
3. The domain receives data and paths as arguments and asks for infrastructure through a
   `Protocol` that the service injects.

**Code**
4. One responsibility per unit: if a function's description needs an "and", it is two
   functions. CI caps complexity at 10 and parameters at 5; aim for about 30 lines.
5. Everything is written in English: code, names, comments, docstrings and documentation.
6. Names use fixed verbs (`load_`, `parse_`, `find_` returns `None`, `get_` raises, `list_`,
   `build_`, `render_`, `validate_`, `check_`, `is_`/`has_`/`can_`) and the guide's glossary:
   `run`, `family`, `scenario_id`, `variant`, `gate`/`check`/`verdict`, `engagement`, `facts`.
   Never synonyms such as `lab`, `instance` or `exercise`.
7. Every public module, class and function has a Google-style docstring (`Args`, `Returns`,
   `Raises`).
8. Comments explain **why** (a decision, an invariant, a trap, an ADR) and never restate the
   code. In security and containment code, cite the ADR or the gate.
9. Full type coverage (`mypy --strict`); external data is validated with Pydantic at the
   boundary; closed value sets are `Enum`s; no magic numbers.
10. Errors are `AdlabError` subclasses raised with `raise ... from exc`; never
    `except Exception`; never a secret in a log, an exception or a fixture.

**Tests**
11. New behavior ships with tests, and a bug fix starts with a failing test. Unit tests never
    touch the network. Never weaken or delete a test to make it pass.

**Way of working**
12. Do only what the task asks; out-of-scope refactoring becomes another issue.
13. Read the surrounding code and follow its patterns before writing.
14. Do not invent APIs: check the documentation for the pinned version. Ask before adding a
    dependency.
15. When the task is ambiguous, ask instead of guessing.
16. Suspend a rule only at the exact spot and say why (`# noqa: S105  # verdict label`).
17. Before saying you are done, show `make lint validate test` passing.
