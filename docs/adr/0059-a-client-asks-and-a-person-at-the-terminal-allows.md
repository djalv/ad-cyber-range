# ADR 0059 — A client asks, and a person at the terminal allows exactly that

- **Status:** Accepted
- **Date:** 2027-01-02
- **Deciders:** Platform maintainer

## Context

ADR-0017 wants every mutation approved locally, bound to an identity, an action, a plan, a revision, a scope, an expiry
and a cost limit, and it says that a message of a model is never a confirmation. ADR-0057 gave plans an id that changes
with everything they stand for. What was open is what a client may ask for, where a request waits, what the person sees,
and what makes sure that the thing built is the thing shown.

## Considered alternatives

- **The client asks the person, through the protocol.** MCP lets a server put a question to the user of the client. The
  client shows it and sends the answer, so the answer is a message that a program can write.
- **The approval is a code that the operator gives to the client.** It would pass through the model, and the model would
  start the operation.
- **Keep approvals in a file, and let the server carry them out.** Whoever can write the file approves. The server would
  also need to change the platform, which it cannot do today.
- **Several requests in a queue.** A client can fill a queue, and somebody who sees twenty requests reads none.
- **A reason with each request.** It would help an honest client, and it is also where a planted instruction would talk
  to the person who decides.

## Decision

1. `request_operation` takes an action and a `plan_id`, and nothing else. There is one action, `deploy`. It writes a
   request and answers with what the operator has to type. It starts nothing. A plan that is blocked cannot be asked
   for.
2. The operation exists only after `adlab assistant setup --allow-requests`, which is a choice of its own. A student's
   client never has it. A request is valid only under the consent it was made under, which is compared each time the
   request is read. So changing the consent is one write, and a client that was asking at that moment gains nothing.
3. One request waits at a time, for one hour. The same plan is the same request. Another plan takes its place under
   another id, so an approval never lands on something that was swapped.
4. `adlab approve` needs a terminal and has no option that says yes. It makes the plan again and shows it with its real
   names and addresses, the variant, the mode, the most it may take and the risks. Nothing on that screen was written by
   the client, its name included.
5. A yes becomes an approval bound to the request, the action, the plan, the revision, the run's id, the variant, the
   mode, whom the client works for, the account at the terminal, a limit and five minutes. It is written to
   `approvals.jsonl` first, and then carried out by the same process. It is never read from a file.
6. An approval is used once. The engine compares the plan and the limit again after it locked the registry and before it
   creates anything. From there on it is a deployment like any other: every gate applies, and a leaking boundary
   quarantines the run.
7. Only the `hardened` variant can be asked for, in the scenario's own mode and with its own seed. An exercise, another
   mode or other names are the operator's choice, with `adlab deploy`.

## Consequences

- (+) There is no way from a client to the platform that does not go through a person. The server's process still has no
  function that changes anything but its own request.
- (+) Any change of the plan, the installation or the version between the question and the work stops it (AI-03).
- (−) A person has to be at the controller within an hour. That is the point.
- (−) Runs that a client asked for have the same people and addresses each time, because the plan shows them.
- (−) A terminal is not proof of a person. A program with a shell on the controller can make one, and could use
  `adlab deploy` just as well. `setup` says so, and the guide shows how to give a client a key that opens no shell.
