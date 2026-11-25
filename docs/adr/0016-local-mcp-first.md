# ADR 0016 — A local MCP server as the first integration

- **Status:** Accepted
- **Date:** 2026-11-23
- **Deciders:** Platform maintainer

## Context

The project wants AI client integration without depending on a specific model or running a public service.

## Decision

The first integration is a **local MCP server**, started by the AI client over stdio and reusing the existing application interfaces. A remote plugin comes later, after a security review, and never gates the self-hosted release.

## Consequences

- (+) No public server; the CLI's logic is reused rather than duplicated.
- (−) MCP availability depends on the client; no student should be assumed able to install a plugin.
