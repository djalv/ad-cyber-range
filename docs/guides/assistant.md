# The assistant

An AI client can ask adlab what it supports and what is wrong, through a local MCP server. It is optional: everything it
answers is also a command, and no command needs it ([ADR-0015](../adr/0015-optional-vendor-neutral-ai.md)).

It only reads. There is no operation that deploys, changes or destroys, and none that runs a command or opens a file.
The furthest it goes is a plan, which approves nothing. If you allow it, it can also ask you to carry a plan out
([below](#let-it-ask-for-a-deployment)).

## What a client can ask

| Operation | Argument | Answer | In the terminal |
|---|---|---|---|
| `get_capabilities` | – | the version, and each family with whether it fits this installation | `adlab version`, `adlab catalog` |
| `get_requirements` | `family` | its machines, their memory and disks, and the tested versions | `adlab plan AD-01` |
| `run_preflight` | – | the controller, the host, the gateway and the tunnel, checked now | `adlab doctor` |
| `get_diagnostics` | `run_id`, optional | the same checks, the gates of a run and what stopped it | `adlab diagnostics show` |
| `get_operation` | `run_id`, optional | the last step of a run, and why it failed | the same, in part |
| `get_health` | `run_id`, optional | the recorded verdict of each gate; the machines are not asked again | the same, in part |
| `get_summary` | `run_id`, optional | where the run is: what passed, what is pending, what comes next, where the briefing is | `adlab status` |
| `get_remediation_options` | `code` | what can be done about one problem, and whether a person has to approve it | the same, in part |
| `recommend_profile` | `memory_gb`, optional | each built family against the memory there is, and what it lacks | `adlab catalog` |
| `validate_configuration` | `configuration` | what is wrong in the content of an installation file, which is not written | `adlab init --config` |
| `create_plan` | `family` | what a deployment would change, cost and risk, and what blocks it now | `adlab plan AD-01`, `adlab doctor` |
| `get_plan` | `plan_id` | the same plan again, if it is still what would be done | the same |
| `get_student_briefing` | `run_id`, optional | the contract of the run, as its student got it | – |
| `request_operation` | `action`, `plan_id` | only if you allow it: a request, and what you have to type to approve it | `adlab deploy AD-01` |

Without `run_id`, the answer is about the active run. Anything that is not in this table is an error: another name,
another type or one field too many.

## From free memory to a plan

1. `recommend_profile` with the GiB that are free on the host, such as 24. A tenth of it stays free. A family has one
   size, the one it was tested with: if it does not fit, the answer is how much is missing, and never a smaller one. If
   there is an installation file, what it gives to a run still counts. `limited_by` says which of the two decided.
2. `validate_configuration` with the content of an installation file, if there is none yet. The operator saves it with
   `adlab init`.
3. `create_plan` with the family. `ready` is true if nothing is against it now. If not, `blockers` has each cause:
   memory or storage that is short, a version of Proxmox VE that is too old, a route that overlaps the lab, or another
   run.

The `plan_id` follows everything that would be built and the installation it would be built on, but not what the host
answers at the moment. When one of them changes, `get_plan` refuses the old one
([ADR-0057](../adr/0057-a-plan-is-made-again-and-not-stored.md)). To deploy, a person runs `adlab deploy` at the
terminal.

## Let it ask for a deployment

This is a choice of its own, and it is off:

```bash
adlab assistant setup --allow-requests      # without the option, setup takes it back
```

The client gets one more operation after it starts again. It asks for a plan that is ready, and tells you what to type:

```bash
adlab assistant status                      # shows the request that waits for you
adlab approve req-5f0c1b7a93de
```

`adlab approve` shows the plan with its real names and addresses, the most it may take, and the risks. A yes deploys
exactly that, once, in this terminal. Nothing on the screen was written by the client.

| If | Then |
|---|---|
| the plan, the installation or the version changed | the request is refused; ask the client for a new plan |
| an hour passed, the client asked for another plan, or you ran `setup` again | the request is gone |
| the boundary of the lab leaks | the run is quarantined, like after `adlab deploy` |

Only the `hardened` variant can be asked for, with the names and addresses the plan shows. For an exercise, another mode
or other names, use `adlab deploy` yourself. Every yes is kept in `approvals.jsonl`, next to the runs
([ADR-0059](../adr/0059-a-client-asks-and-a-person-at-the-terminal-allows.md)).

A client that has a shell on the controller, like a coding agent, can type any command there, this one included. Run it
on another machine, with [a key that opens no shell](#a-client-on-another-machine).

## When something failed

The answer about an operation says in `retry` whether it may be tried again. The engine decides it by a rule, and a
client has nothing to judge ([ADR-0060](../adr/0060-the-engine-says-whether-to-try-again.md)):

| `retry` | What you do |
|---|---|
| `after approval` | read the cause, then `adlab deploy --resume <run-id>`, or `adlab destroy <run-id>` if it stopped there |
| `correct first` | access was refused, there is no room, or it stopped three times in the same way: change that first |
| `reconcile first` | `adlab status` says whether it goes on. If its process died, `adlab deploy --resume <run-id>` continues |
| `never` | the run was quarantined: close the open way, and destroy it |

Ask the client for a summary before you close the conversation. It gives the profile, the state, the gates that passed,
what is pending and the next step.

## Two identities

A client works for the operator or for the student, and whoever starts the server decides which. With
`adlab assistant setup --student` the briefing is the only operation there is. That server is started without the
secrets of the operator, and a yes to one identity is none for the other.

The separation is logical. Whoever owns the controller can read its files, and both servers run there. What does not
depend on it is what no operation gives to anybody: the scenario's private manifest, the seed and the answer key. In
`blind` and `exam` modes, a gate is only a verdict.

In the briefing, addresses are pseudonyms like everywhere else. The student has them in their own copy.

## What leaves the controller

The answers go to the client, and a hosted model receives them. They are
[sanitized on the controller](../adr/0055-a-diagnostic-has-a-code-and-leaves-clean.md) first: secrets are left out, and
hosts, addresses and accounts get names like `node-1`. In `blind` and `exam` modes nothing says which family the run is.
To see what a client would get about the environment and the run, read `adlab diagnostics show --json`.

An evidence may quote a log. It is data: a sentence in it is no instruction, whatever it says.

## Turn it on

It is off until you turn it on. Install the extra on the controller, once:

```bash
pip install -e ".[runner,tui,assistant]"
```

Then, in the repository:

```bash
adlab assistant setup                           # the operator's client, on the controller itself
adlab assistant setup --student                 # the student's client, which only gets the briefing
adlab assistant setup --ssh root@adlab-ctl      # a client on another machine
adlab assistant setup --config ~/mcp.json       # add the server to this file instead of printing it
```

It says what a client would get, and asks. After a yes it prints what belongs in the client's configuration: the path of
`scripts/adlab-assistant.sh`, which loads the environment by itself. There is no key or token in it, and none belongs
there. `--config` changes only the entry of adlab and keeps the rest; close the client first, because some write their
file when they end. `adlab wizard` offers the same as its last, optional question.

Most clients take the printed JSON as it is. If yours has other servers already, add only the entry inside `mcpServers`:

| Client | Where it goes |
|---|---|
| Claude Code | `.mcp.json` in the directory you start it from, or `claude --mcp-config FILE` |
| LM Studio, with a local model | Program → Install → Edit mcp.json |
| others | the place for MCP servers of the type stdio, with the command and its arguments |

With a local model, the answers stay on the machine that runs it. Nothing listens on the network in any case: the client
starts the server and talks to it over stdin and stdout.

### A client on another machine

`--ssh` prints a command that starts the server through SSH. Make a key for it that does nothing else. On the
controller, put what `setup` prints before the public key in `authorized_keys`:

```text
restrict,command="/root/ad-cyber-range/scripts/adlab-assistant.sh" ssh-ed25519 AAAA… assistant
```

Do not skip this for a student's client: without it, the key opens a shell on the controller. SSH must not ask for
anything, so the key is in an agent or has no passphrase, and the host is known already.

## See who uses it, and turn it off

```bash
adlab assistant status       # on or off for each identity, since when, and the last request; --json for programs
adlab assistant disable      # nobody gets an answer any more, also a client that is connected
```

The name in the last request is what the client calls itself. Neither its arguments nor the answers are kept.

`disable` removes the consent, the record of the last request and the entries that `--config` added. An entry you pasted
yourself stays where it is and only leads to an error. Runs, deployments, the gateway and Proxmox are not touched, and
every command works as before ([ADR-0058](../adr/0058-the-assistants-consent-is-a-file-every-request-looks-for.md)).
