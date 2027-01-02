# The assistant

An AI client can ask adlab what it supports and what is wrong, through a local MCP server. It is optional: everything it
answers is also a command, and no command needs it ([ADR-0015](../adr/0015-optional-vendor-neutral-ai.md)).

It only reads. There is no operation that deploys, changes or destroys, and none that runs a command or opens a file.

## What a client can ask

| Operation | Argument | Answer | In the terminal |
|---|---|---|---|
| `get_capabilities` | – | the version, and each family with whether it fits this installation | `adlab version`, `adlab catalog` |
| `get_requirements` | `family` | its machines, their memory and disks, and the tested versions | `adlab plan AD-01` |
| `run_preflight` | – | the controller, the host, the gateway and the tunnel, checked now | `adlab doctor` |
| `get_diagnostics` | `run_id`, optional | the same checks, the gates of a run and what stopped it | `adlab diagnostics show` |
| `get_operation` | `run_id`, optional | the last step of a run, and why it failed | the same, in part |
| `get_health` | `run_id`, optional | the recorded verdict of each gate; the machines are not asked again | the same, in part |

Without `run_id`, the answer is about the active run. Anything that is not in this table is an error: another name,
another type or one field too many.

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
