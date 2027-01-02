# ADR 0056 — The assistant's server is a table of questions

- **Status:** Accepted
- **Date:** 2027-01-02
- **Deciders:** Platform maintainer

## Context

ADR-0016 chose a local MCP server and ADR-0017 typed operations. ADR-0055 made answers that may leave the controller.
What was open is how the server is made: what it may depend on, what an operation is, what happens to a request that is
not in the contract, and whose credentials the checks use.

## Considered alternatives

- **The protocol by hand.** No dependency, but the protocol has had several versions, and each client speaks its own.
- **The SDK's high-level server.** Each operation is a decorated function, and its schema follows from the signature. A
  contract that somebody reviews should be written down, not follow from code.
- **Run `adlab … --json` for each question.** The answers of `doctor`, `catalog` and `status` name hosts and paths, and
  an interface may not start processes.
- **Start without any credential.** Then Proxmox and the gateway would always be UNKNOWN, and an assistant would look
  for a problem that does not exist.
- **A read-only Proxmox token for the assistant.** It is the narrowest right. It is also one more account on the host,
  which the installer would have to create and check. The contract does not change if it comes later.

## Decision

1. The server uses the low-level API of the official Python SDK, pinned, as the optional extra `assistant`. Only
   `adlab.assistant` imports it, and import-linter checks that. Without the extra, every other command works.
2. `adlab.assistant.contract` is a table. Each row has a name, a description, a closed schema of its arguments, the model
   of its answer, and one use case of `adlab.service` that only reads. A test lists the use cases the package may reach.
3. The six questions have the answers of the command line: `get_capabilities` (`version`, `catalog`),
   `get_requirements` (`plan`, without names and addresses), `run_preflight` (`doctor`), and `get_diagnostics`,
   `get_operation` and `get_health` (`diagnostics show`, whole and in two parts). What `catalog` and `doctor` say about
   this installation is sanitized first.
4. An unknown operation, a missing argument, another type or an extra field is refused. The refusal names the field and
   does not repeat its value.
5. An error is a diagnostic with its code. A defect of adlab leaves only the name of its type, in the answer and on
   stderr, because clients keep what a server prints.
6. No operation takes or returns a credential. The service runs in the same process and uses the environment the process
   was started with, like any other `adlab` command. The values of its secrets are masked in every answer.
7. One request is worked on at a time. When the client goes away, the check that had begun ends by itself, and the
   process with it.

## Consequences

- (+) A client can find out what is supported and what is wrong, and has nothing to change it with.
- (+) A new operation is one row and its tests, and a reviewer sees the whole contract in one file.
- (−) The process holds the credentials of whoever starts it. What keeps them from being used for more is the table, and
  not a right that Proxmox refuses.
- (−) The SDK brings 13 more packages, among them a web server that is never started.
- (−) A client that clears the environment gets UNKNOWN for Proxmox and the gateway.
- (−) Questions wait for each other: if the host does not answer, the next one waits for the time-out too.
