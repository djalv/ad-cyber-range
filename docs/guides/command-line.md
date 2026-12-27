# The command line, for people and for scripts

## Exit codes

| Code | Meaning | Examples |
|---|---|---|
| `0` | It did what you asked, or has nothing bad to report | a run is READY; `adlab status` with no active run |
| `1` | It ran and found a problem | a gate failed; a deployment stopped half-way; an invalid manifest; not enough memory |
| `2` | It could not run, or refused to | an unknown run or option; `adlab next` while a session is open |

After a `1` from `deploy`, `reset`, `next` or `destroy`, something may have been created: look at
`adlab status`. After a `2` from one of them, nothing was changed.

`adlab status` reports a failed run and exits with `0`, because the report itself went well. A script
reads the run's `state`.

## JSON

Every command that only reads takes `--json`. The object goes to the standard output, and messages about
errors go to the standard error, so the two never mix.

| Command | Object |
|---|---|
| `adlab version` | `version` |
| `adlab catalog` | `families[]`: the catalog's entry, `fits` (`true`, `false`, or `null` when nobody can tell) and `note` |
| `adlab doctor` | `ready`, `checks[]`: `name`, `verdict`, `detail`, `mandatory` |
| `adlab validate` | `valid`, `files[]`: `path`, `errors[]` |
| `adlab plan` | `run_id`, `scenario`, `revision`, `domain`, `minutes`, `memory[]` for each node, `vms[]` |
| `adlab status` | `null` with no active run; otherwise `run_id`, `mode`, `scenario`, `state`, `access`, `failure`, `resumable`, `history[]`, `gates[]` |
| `adlab logs RUN` | `run_id`, `logs[]`: `phase`, `updated_at` |
| `adlab logs RUN PHASE` | `run_id`, `phase`, `text` |

A key may be added in any version. Removing or renaming one is noted in the changelog. Times are in UTC.

```bash
adlab status --json | jq -r .state
adlab status --json | jq -r '.gates[] | select(.verdict != "PASS") | "\(.gate) \(.id)"'
adlab catalog --json | jq -r '.families[] | select(.fits) | .id'
```

## Switch to the next exercise

```bash
adlab next --mode guided                      # the first untrained family of the catalog
adlab next --mode blind --variant default     # one drawn among the untrained, without its name
adlab next --mode blind --destroy <run-id>    # also when the active run is not FINISHED
```

It never destroys a run that is not FINISHED unless you name it, and it chooses the next family, and
checks that it fits, before destroying anything
([ADR-0032](../adr/0032-next-draws-from-the-untrained-families.md)).

## When a deployment stops

1. `adlab status` names the step that stopped, says why, and gives the commands that can follow.
2. `adlab logs <run-id>` lists the logs, the last one written at the end. `adlab logs <run-id> <phase>`
   shows one. Passwords were masked when it was written.
3. Then choose:

| What you see | Do |
|---|---|
| `FAILED`, and the cause is outside the run: a host that did not answer, a full disk, a playbook you have fixed | `adlab deploy --resume <run-id>`: it goes on from the last finished phase and judges every gate again |
| `FAILED`, and the run itself is wrong: a VM changed by hand, another variant or revision wanted | `adlab destroy <run-id>`, or `adlab reset <run-id>` to deploy the same exercise again |
| `FAILED` while it was being destroyed | `adlab destroy <run-id>` again |
| `QUARANTINED` | close the way out of the lab that the gate found, then `adlab destroy <run-id>`: a quarantined run is never resumed |

In the blind and exam modes, `adlab status` says only which step stopped, by its number. The logs name
the family's phases and machines, so `adlab logs` asks for `--reveal`.
