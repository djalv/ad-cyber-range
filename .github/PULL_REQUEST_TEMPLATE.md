## What changes

<!-- Short and to the point. Link the issue: Closes #___ -->

## Type

- [ ] feat  - [ ] fix  - [ ] docs  - [ ] refactor  - [ ] test  - [ ] build  - [ ] ci  - [ ] chore

## Checklist

- [ ] `make lint` passes (ruff, mypy --strict, architecture contracts, yamllint, ansible-lint)
- [ ] `make validate` passes (manifests are valid)
- [ ] `make test` passes (coverage ≥ 90%)
- [ ] Follows [`docs/engineering/coding-standards.md`](../docs/engineering/coding-standards.md): one responsibility per function, glossary names, Google docstrings, comments that explain why
- [ ] New tests cover the new behavior; no test was weakened
- [ ] No rule was suspended without a reason on the same line
- [ ] Docs and ADRs are updated where an architectural decision changed
- [ ] `CHANGELOG.md` is updated (Unreleased)

## Security and isolation review

- [ ] The change **keeps** the containment gates (G2a–G2f) intact, or does not touch them
- [ ] No secrets, state, issued VPN profiles or evidence are added to the repository
- [ ] Scenarios: the family's invariants still hold and the briefing stays sanitized

## How it was verified

<!-- Commands you ran and the relevant output -->
