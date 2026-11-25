# ADR 0009 — A Python installer with a CLI and a TUI

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

Operators should not have to memorize the order of dozens of playbooks and commands, and installation has to be approachable for people new to hypervisors.

## Decision

The platform is a **Python** application: **Typer** (CLI), **Textual** (TUI), **Rich** (logs and tables), **Pydantic** (models), **Jinja2** (generated artifacts) and **Ansible Runner** (execution). The TUI calls the same application interface as the CLI; it is never a web app exposed on the exercise network.

## Consequences

- (+) A single, testable interface, with dependency versions pinned in lock files.
- (−) The project is tied to the Python ecosystem, which is acceptable.
