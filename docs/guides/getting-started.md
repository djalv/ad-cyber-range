# Getting started

> **Read first:** the [security policy](../../SECURITY.md) and the
> [support matrix](../support-matrix.md). Nothing in this project may be provisioned on a
> production network.

This guide covers what **works today** (milestone **M0**): the control CLI, manifest validation
and the catalog. Real lab provisioning arrives with **M1** (see the [roadmap](../roadmap.md)).

## 1. Prerequisites

- Python ≥ 3.11 on the **controller**: a trusted machine, **never** a vulnerable VM.
- Optional, to check infrastructure code locally: `terraform`, `ansible-lint`, `packer`.
- For M1: a supported Proxmox VE host with a narrowly scoped automation account.

## 2. Install the CLI

```bash
git clone https://github.com/djalv/ad-cyber-range.git
cd ad-cyber-range
make setup          # virtualenv, the CLI in editable mode and pre-commit hooks
# or, without make:
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
```

## 3. Explore

```bash
adlab version
adlab doctor                  # checks the software and the platform, changing nothing
adlab catalog                 # lists the 42 families, and which fit this installation
adlab catalog --level advanced
adlab validate                # validates every manifest.yaml and family.yaml (same as make validate)
make test                     # tests with the coverage floor
```

Without an installation file `adlab doctor` checks only the software, says so and exits with 1. That is
the expected result on a machine that only develops.

### Plan a run

`adlab plan` shows the VMs, memory, disk, networks and time a scenario needs, and says what is
missing when it does not fit. It creates nothing. Describe your nodes first:

```bash
adlab init                    # looks at the host, asks what it cannot know, then writes the file
adlab wizard                  # or step by step on the controller, up to an approved installation
adlab plan AD-01 --placement single
adlab plan AD-01 --out DIR    # also writes run.auto.tfvars.json and inventory.yml to DIR
```

The file is `~/.config/adlab/installation.yaml`, or `ADLAB_INSTALLATION_FILE`. It holds no secret, and
`adlab init --config FILE` installs one you wrote or versioned. Fill in
`network.protected` with care: it lists the machines that no run may ever reach, and gate G2 tries
exactly those.

### Deploy a run

`adlab deploy` creates the run's VMs and configures them, on the controller only: it needs Terraform,
Ansible, the environment and the secret store. Open the admin path first, from the laptop
([networking/wireguard](../../networking/wireguard/README.md)): without it Ansible reaches no VM.

```bash
pip install -e ".[runner]"    # once: ansible-runner
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
adlab deploy AD-01                        # the hardened variant; add --variant default for the exercise
adlab deploy --resume <run-id>            # after a failure: continue from the last finished phase
adlab reset <run-id>                      # destroy it and deploy the same exercise as a new run
adlab destroy <run-id>                    # delete its VMs, check that none is left, delete its secrets
```

It starts by trying the lab's boundary from every segment, before any VM exists, and ends in
READY after gates G0 to G5 pass (`adlab status` shows the verdicts). A boundary with a way out
quarantines the run: close it, destroy the run and deploy again. `adlab logs <run-id>` shows what each
phase said, and [the command line](./command-line.md#when-a-deployment-stops) explains what to do after
a failure. `adlab destroy` works from any state and needs no admin
path; what it reports and does not delete is explained in
[left-over VMs and disks](./proxmox-automation-account.md#left-over-vms-and-disks).

## 4. Run a scenario (from M1)

```bash
cp .env.example .env          # fill in the endpoints; NEVER commit .env
adlab plan   AD-01 --placement single
adlab deploy AD-01 --mode guided --seed 82914
adlab status
adlab vpn export <run-id> --public-key KEY > wg-adlab.conf   # opens the lab to that key; the
                              # student's domain account appears on the terminal, not in the file
# ... work through the engagement ...
adlab finish  <run-id>        # close the window and revoke access
adlab report  <run-id>
adlab destroy <run-id>        # removes only this run
```

## 5. Create or edit a scenario

1. Copy `scenarios/_template/manifest.yaml` to `scenarios/AD-XX-<codename>/manifest.yaml`, and
   describe the VMs, roles and segments in `family.yaml` beside it
   ([`schemas/family.schema.json`](../../schemas/family.schema.json); AD-01 is the example).
2. Write the **public** `briefing.md` and `engagement.yaml` (no answer key).
3. Write the family's Ansible roles: reusable roles stay secure by default, and the risk
   condition goes only into `ansible/roles/scenario_<family>/tasks/<variant>.yml`, with a
   `hardened` no-op and a `README.md` stating the condition (AGENTS.md, ADR-0025).
4. Write `ansible/playbooks/gate_ad<NN>.yml`, the family's own checks for gates G4 and G5
   ([ADR-0030](../adr/0030-a-family-checks-its-own-exercise.md); AD-01 is the example).
5. Register the family in `scenarios/catalog.yaml` and `docs/catalog.md`.
6. Run `make lint validate test` and open a PR (see [CONTRIBUTING](../../CONTRIBUTING.md)).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `adlab: command not found` | Activate the virtualenv (`. .venv/bin/activate`) or use the `make` targets |
| CI reports invalid manifests | Run `adlab validate` locally and fix the errors it lists |
| `adlab doctor` reports a missing module | `pip install -e ".[dev,tui,runner]"` |
