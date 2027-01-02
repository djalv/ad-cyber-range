# ADR 0058 — The assistant's consent is a file that every request looks for

- **Status:** Accepted
- **Date:** 2027-01-02
- **Deciders:** Platform maintainer

## Context

Until now the assistant was on as soon as its extra was installed: whoever could start `adlab assistant serve` got
answers. The specification (§14.3) wants it opt-in, with a way to see it and a way to take it back. A client starts the
server itself and may keep it running for days, often from another machine, and adlab does not control the client. A
configuration file that is corrected or deleted there does not stop a server that runs here.

## Considered alternatives

- **The client's configuration is the consent.** There would be nothing to keep here, and nothing to revoke: another
  client, or a copy of the file, would go on.
- **A setting in `installation.yaml`.** That file describes the platform. Its content is part of every plan's id, so
  turning the assistant on would make every plan an old one.
- **Stop the server's processes to revoke.** A process that starts a second later would answer again.
- **Write into the configuration of each known client by itself.** There are many, each has its own place and format,
  and some rewrite their file while they run.

## Decision

1. `adlab assistant setup` says what a client would get, asks, and writes a file for one identity beside the runs. The
   operator's assistant and the student's are separate, and so are their files. Nobody at the terminal is a no; a
   script agrees with `--yes`.
2. Every request looks for the file, and so does `adlab assistant serve` when it starts. Without it, or if it cannot be
   read, the answer is the error `error.assistant-off`. `adlab assistant disable` removes it first and everything else
   afterwards, so a client that is connected gets nothing more, whatever happens to its configuration.
3. What the client needs is the path of `scripts/adlab-assistant.sh`, which loads the environment itself. It is printed
   in the form most clients share (`mcpServers`), or added to a file the operator names with `--config`. No key, token
   or address of the platform is in it. `disable` removes exactly what was added.
4. The student's server starts without the secrets of the operator, because it has no use for them.
5. For a client on another machine, `--ssh` prints a command that starts the server through SSH, and what limits the key
   to this one command. Nothing listens on the network.
6. The server writes one thing, for `adlab assistant status`: when the last request came, which operation it was, what
   the client calls itself and whether it got an answer. It is a second file, so that writing it can never give a
   consent back. Neither arguments nor answers are kept.

## Consequences

- (+) Revoking works at once, without the client's help, and leaves nothing behind on the platform. Runs, the gateway
  and Proxmox are not touched, because the assistant never had anything there.
- (+) The wizard can offer the assistant last, and the command line does not notice whether it is on (AI-01).
- (−) The consent is for an identity, not for one client: a client that starts the same script uses it too. Its name in
  `status` is what it says of itself, and proves nothing.
- (−) An entry that was pasted by hand has to be removed by hand. It only leads to an error by then.
- (−) Without a limited key, a client with SSH access to the controller can do whatever that key can do.
