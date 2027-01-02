# ADR 0055 — A diagnostic has a code, and leaves the controller clean

- **Status:** Accepted
- **Date:** 2027-01-02
- **Deciders:** Platform maintainer

## Context

ADR-0018 asks for diagnostics that are deterministic and sanitized on the controller. Until now a check had a name and a
sentence, an error had a message, and the advice was written wherever it was needed. Nothing could be cited in an issue,
and everything was meant for the operator's own terminal: messages name hosts, addresses and accounts. The assistant and
the bundle for an issue need the same facts without what must not leave.

## Considered alternatives

- **Clean in the MCP server.** It is the first place they would leave from. The bundle for an issue would need a second
  filter, and the two would soon differ.
- **Clean `adlab doctor` and `adlab status` as well.** The operator would have to find out which host `node-1` is, on
  the machine where they may read everything.
- **Leave names and addresses out altogether.** Two messages about the same host could no longer be told from messages
  about two hosts.
- **Plain digests as pseudonyms.** Whoever has the digest of a private address finds the address by trying all of them.
- **Recognize secrets by their shape alone.** A password has none.

## Decision

1. `adlab.preflight.register` has one entry for each code: what it means, and what can be done about it. A check has a
   code like `check.tunnel`, a gate one like `gate.g2`, and an error one like `error.run-locked`, which is part of its
   type. A code can be added, and none comes to mean something else. Tests refuse a code without an entry and an entry
   nobody uses.
2. A remedy is a sentence, the place to read more, and whether a person has to approve it at the terminal. There is no
   field for a command (ADR-0017).
3. `schemas/diagnostic.schema.json` and `schemas/operation.schema.json` are the contract. They are closed and every text
   in them has a limit.
4. `adlab.service.collect_diagnostics` is the only way out, and `adlab diagnostics show` prints it. Every text that
   comes from outside goes through one sanitizer, which makes one line of at most 500 characters:
   - secrets are found by value (the run's own while its files are open, and the variables of the process that are
     named like a secret) and by shape (private keys, tickets, hashes, tokens, `password=…`), also in JSON that
     another JSON quotes;
   - a text that quotes a VPN profile, a Terraform state, an answer key or a list of identities is dropped as a whole;
   - the hosts that the controller is configured with get names like `node-1` or `gateway`; any other address or account,
     and the names that home networks use (`.lan`, `.local`), become pseudonyms.
5. A pseudonym is made with a key that the controller draws once and never shows (HMAC-SHA256). It is the same in every
   answer of one installation, and says nothing in another.
6. In Blind and Exam modes, a phase has a number, a gate has only its verdict, and the reason of a failure and the place
   of its log are left out.
7. The run's record keeps the code of what stopped a step. This is version 4 of the record; `adlab upgrade` rewrites
   older ones.

## Consequences

- (+) An issue, a script and an assistant can name a problem in the same way, in every version.
- (+) There is one filter to test, with secrets planted in every source (AI-05).
- (−) The evidence is harder to read than the operator's own screen. `doctor`, `status` and `logs` still show the real
  names.
- (−) A password without a label is only recognized while it is known by value. The passwords of a sealed run are masked
  where the run wrote them, in its logs and its record, and not in a text from anywhere else.
- (−) A public host name that is not configured anywhere stays as it is, because nothing tells it from a file's name.
- (−) What follows `authorization:` or `passphrase:` is left out to the end of the text, with whatever else it said.
- (−) Somebody who adds a check or an error also writes its entry, or the tests fail.
