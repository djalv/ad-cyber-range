# The assistant

An AI client can ask adlab what it supports and what is wrong, through a local MCP server. It is optional: everything it
answers is also a command, and no command needs it ([ADR-0015](../adr/0015-optional-vendor-neutral-ai.md)).

It only reads. There is no operation that deploys, changes or destroys, and none that runs a command or opens a file.
The furthest it goes is a plan, which is stored nowhere and approves nothing.

## What a client can ask

| Operation | Argument | Answer | In the terminal |
|---|---|---|---|
| `get_capabilities` | – | the version, and each family with whether it fits this installation | `adlab version`, `adlab catalog` |
| `get_requirements` | `family` | its machines, their memory and disks, and the tested versions | `adlab plan AD-01` |
| `run_preflight` | – | the controller, the host, the gateway and the tunnel, checked now | `adlab doctor` |
| `get_diagnostics` | `run_id`, optional | the same checks, the gates of a run and what stopped it | `adlab diagnostics show` |
| `get_operation` | `run_id`, optional | the last step of a run, and why it failed | the same, in part |
| `get_health` | `run_id`, optional | the recorded verdict of each gate; the machines are not asked again | the same, in part |
| `get_remediation_options` | `code` | what can be done about one problem, and whether a person has to approve it | the same, in part |
| `recommend_profile` | `memory_gb`, optional | each built family against the memory there is, and what it lacks | `adlab catalog` |
| `validate_configuration` | `configuration` | what is wrong in the content of an installation file, which is not written | `adlab init --config` |
| `create_plan` | `family` | what a deployment would change, cost and risk, and what blocks it now | `adlab plan AD-01`, `adlab doctor` |
| `get_plan` | `plan_id` | the same plan again, if it is still what would be done | the same |
| `get_student_briefing` | `run_id`, optional | the contract of the run, as its student got it | – |

Without `run_id`, the answer is about the active run. Anything that is not in this table is an error: another name,
another type or one field too many.

## From free memory to a plan

1. `recommend_profile` with the GiB that are free on the host, such as 24. A tenth of it stays free. A family has one
   size, the one it was tested with: if it does not fit, the answer is how much is missing, and never a smaller one. If
   there is an installation file, what it gives to a run still counts.
2. `validate_configuration` with the content of an installation file, if there is none yet. The operator saves it with
   `adlab init`.
3. `create_plan` with the family. `ready` is true if nothing is against it now. If not, `blockers` has each cause:
   memory or storage that is short, a version of Proxmox VE that is too old, a route that overlaps the lab, or another
   run.

The `plan_id` follows everything that would be built and the installation it would be built on, but not what the host
answers at the moment. When one of them changes, `get_plan` refuses the old one
([ADR-0057](../adr/0057-a-plan-is-made-again-and-not-stored.md)). To deploy, a person runs `adlab deploy` at the
terminal.

## Two identities

A client works for the operator or for the student, and whoever starts the server decides which. With
`adlab assistant serve --student` the briefing is the only operation there is. That server needs no credential: start it
without loading the environment.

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

## Start it

Install the extra on the controller:

```bash
pip install -e ".[runner,tui,assistant]"
```

The client starts the server itself and talks to it over stdin and stdout; nothing listens on the network. The command is
`adlab assistant serve`, in the repository, with the environment loaded like for any other command:

```bash
cd /root/ad-cyber-range && . .venv/bin/activate
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
exec adlab assistant serve
```

Put these lines in a script and give its path to the client. Never write a token in the client's configuration. Most
clients start a server with a nearly empty environment: without the two lines in the middle, the checks of Proxmox and
of the gateway answer UNKNOWN.

To stop it, close the client. A check that had begun ends by itself and changes nothing.
