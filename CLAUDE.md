# CLAUDE.md

Project context, the scenario role convention, the boundaries and the coding rules live in
`AGENTS.md`, imported below so there is a single source of truth.

@AGENTS.md

## Claude Code specifics

- Run `make lint validate test` before calling a task done, and show the output.
- Commit and push only when asked; commit messages follow Conventional Commits.
- When you create an `ansible/roles/scenario_*` role, create its `README.md` in the same change
  (see `AGENTS.md`).
