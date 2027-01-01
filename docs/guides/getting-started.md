# Getting started

> **Read first:** the [security policy](../../SECURITY.md) and the [support matrix](../support-matrix.md). Nothing in
> this project may be provisioned on a production network.

- [Install the lab](#install-the-lab) on a Proxmox host of your own, and [run an exercise](#run-an-exercise).
- [Work on the code](#work-on-the-code) needs neither Proxmox nor Windows.

> The installation has been tried on the reference host, which was prepared step by step, and against an imitation of a
> clean one. A clean host is the last test before v0.1.0 ([M1](../acceptance/M1.md)). If a step fails for you, it is
> a defect of this page: please report it.

## Install the lab

Plan an afternoon. Most of it is Windows Update inside the image builds, which needs nobody.

| Part | What it is | Where |
|---|---|---|
| Host | Proxmox VE 9 on a machine with 16 GB of RAM or more, 4 cores and a 250 GB SSD | yours |
| Controller | A small Debian container with `adlab`, Terraform, Ansible and the secrets. **Never a lab machine** | on the host |
| Gateway | An OPNsense VM: the only way in or out of the lab | on the host |
| Student's machine | A Kali with WireGuard. It holds no secret of the lab | another computer, or a VM on one |

The addresses below are the reference installation's. Yours differ in the management network; the lab itself is
always `10.29.0.0/16`, and the tunnel `10.220.0.0/24` ([network plan](../network-plan.md)). Neither may exist in your
network.

### 1. The host

1. Install Proxmox VE with a static address, and make SSH accept keys only
   ([the host](./proxmox-host.md)).
2. Load WireGuard at boot, because the container uses the host's kernel:
   `echo wireguard > /etc/modules-load.d/wireguard.conf && modprobe wireguard`.
3. Add the lab's bridge with `scripts/lab-bridge.sh` ([how](./proxmox-host.md#the-lab-bridge)). It has no network card
   and gives the host no address: that is what keeps the lab inside.
4. Put the Windows Server 2022, Windows 11 Enterprise and virtio-win ISOs in the storage `local`. The names and SHA-256 are in
   [`packer/images.yaml`](../../packer/images.yaml). Microsoft offers the first two as evaluations.

### 2. The controller

On the host, with a Debian 13 template downloaded in the storage `local`:

```bash
pct create 200 local:vztmpl/<the debian-13 template> --hostname adlab-ctl --unprivileged 1 \
  --features nesting=1 --cores 1 --memory 512 --swap 512 --rootfs local-lvm:8 --onboot 1 \
  --net0 name=eth0,bridge=vmbr0,firewall=1,ip=192.168.1.240/24,gw=192.168.1.1 \
  --ssh-public-keys <your key.pub>
pct start 200
```

In the container, install the tools in the versions of the [support matrix](../support-matrix.md#image-templates).
Terraform and Packer are zip files from HashiCorp; check their signatures.

```bash
apt install git make python3-venv pipx age wireguard-tools xorriso jq
pipx install ansible-core==2.22.0 && pipx inject ansible-core pywinrm==0.5.0
git clone https://github.com/djalv/ad-cyber-range.git && cd ad-cyber-range
python3 -m venv .venv && .venv/bin/pip install -e ".[runner,tui]"
ansible-galaxy collection install -r ansible/collections/requirements.yml
```

Then the secret store, once: the three commands of
[its section](./proxmox-automation-account.md#the-secret-store). Keep a copy of the age identity in a password manager.
Without it, neither the secrets nor the files of a run can ever be read again.

Copy `.env.example` to `.env` and fill in the addresses. Let the container trust the host's certificate:
`/etc/pve/pve-root-ca.pem` of the host goes to `/usr/local/share/ca-certificates/pve-root-ca.crt`, followed by
`update-ca-certificates`.

### 3. The gateway

Follow [a new gateway from the image](../../networking/opnsense/README.md#a-new-gateway-from-the-image). It downloads
the official image, checks its signature, and starts it with its cable unplugged until it has your configuration. Do
not skip that: the image's own configuration is a DHCP server on 192.168.1.1.

### 4. The installation

On the controller, from an `ssh -A` session:

```bash
. .venv/bin/activate
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
adlab wizard              # describe the installation, see the plan, approve it; builds the images
eval "$(adlab-secrets env)"      # again: the wizard has just stored the new tokens
```

Leave the key of the gateway's API user empty: it does not exist before the next step. The wizard also asks which
machines no run may ever reach. Take your time there: gate G2 tries exactly those before every run.
`adlab init` and `adlab install` do the same without the screens
([the command line](./command-line.md#install-step-by-step)).

### 5. The tunnel and the policy

1. Make the controller's key and its tunnel ([WireGuard](../../networking/wireguard/README.md#the-controllers-tunnel)).
2. `adlab gateway --controller-key "$(wg pubkey < /etc/wireguard/wg-adlab.key)"` shows the containment policy as a
   plan and applies it when you approve it.
3. Put the gateway's public key in the controller's tunnel and start it: `systemctl enable --now wg-quick@wg-adlab`.
4. Create [the engine's API user](../../networking/opnsense/README.md#the-engines-api-user) on the gateway.

### 6. Check it

```bash
adlab doctor              # every line PASS, and "ready"
adlab install --plan      # nothing to change
adlab gateway --plan      # nothing to change
adlab plan AD-01          # what the first run needs, and whether it fits
```

Then take the first [backup](./backups.md), and read the [emergency runbook](../runbooks/emergency.md) once while
nothing is wrong.

## Run an exercise

### Deploy a run

On the controller, with the environment loaded in the shell:

```bash
. .venv/bin/activate; set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
adlab deploy AD-01                        # the hardened variant; add --variant default for the exercise
adlab status                              # where it is, every gate, and why it stopped if it did
```

It tries the lab's boundary from every segment before any VM exists, and ends in READY after gates G0 to G5 pass, in
about 40 minutes on the reference host. `adlab deploy --resume <run-id>` continues after a failure, from the last
finished phase ([when a deployment stops](./command-line.md#when-a-deployment-stops)). A boundary with a way out
quarantines the run: close it, destroy the run and deploy again.

### Let the student in

The student makes a key pair on their own machine ([WireGuard](../../networking/wireguard/README.md#the-students-tunnel))
and gives you only the public key:

```bash
adlab vpn export <run-id> --public-key KEY > wg-adlab.conf
```

The file goes to the student, with the contract that the command names. The account they start with appears on the
terminal, not in the file. The window starts here and closes by itself
([the engagement](./command-line.md#an-engagement-from-the-first-access-to-its-end)). The briefing is
`scenarios/<family>/briefing.md`; hand it over only in Guided mode, because it names the theme. The
contract has everything else.

### End it

```bash
adlab finish <run-id>         # shuts the student out for good, before the window closes by itself
adlab reset <run-id>          # the same exercise again, as a new run with new passwords
adlab destroy <run-id>        # deletes its VMs, checks that none is left, deletes its secrets
adlab runs                    # what stays: every run, and how it ended
```

`adlab destroy` works from any state. What it reports and does not delete is explained in
[left-over VMs and disks](./proxmox-automation-account.md#left-over-vms-and-disks).

## Work on the code

```bash
git clone https://github.com/djalv/ad-cyber-range.git && cd ad-cyber-range
make setup                    # virtualenv, the CLI in editable mode and pre-commit hooks
. .venv/bin/activate
adlab catalog                 # the 42 families
adlab validate                # every manifest.yaml and family.yaml
make lint validate test       # what CI runs
```

Without an installation file `adlab doctor` checks only the software, says so and exits with 1. That is the expected
result on a machine that only develops. To try `adlab plan`, write a file with `adlab init`.

### Create or edit a scenario

1. Copy `scenarios/_template/manifest.yaml` to `scenarios/AD-XX-<codename>/manifest.yaml`, and
   describe the VMs, roles and segments in `family.yaml` beside it
   ([`schemas/family.schema.json`](../../schemas/family.schema.json); AD-01 is the example).
2. Write the **public** `briefing.md` and `engagement.yaml` (no answer key). Besides the questions, the scope and the
   window, the contract needs `guidance` (the theme, for the Guided mode), `blind` (the same client and questions in words
   that do not name the theme), and the `authentication`, `stop_conditions` and `evidence` that every family words alike.
   `adlab validate` does not read this file; `make test` does.
3. Write its study text ([docs/learn](../learn/README.md)), before the lab.
4. Write the family's Ansible roles: reusable roles stay secure by default, and the risk
   condition goes only into `ansible/roles/scenario_<family>/tasks/<variant>.yml`, with a
   `hardened` no-op and a `README.md` stating the condition (AGENTS.md, ADR-0025).
5. Write `ansible/playbooks/gate_ad<NN>.yml`, the family's own checks for gates G4 and G5
   ([ADR-0030](../adr/0030-a-family-checks-its-own-exercise.md)), and `retest_ad<NN>.yml`, which tells after a fix whether
   the exposure is gone ([ADR-0047](../adr/0047-the-student-applies-the-fix-they-recommended.md)). AD-01 has both.
6. Register the family in `scenarios/catalog.yaml` and `docs/catalog.md`.
7. Run `make lint validate test` and open a PR (see [CONTRIBUTING](../../CONTRIBUTING.md)).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `adlab: command not found` | Activate the virtualenv: `. .venv/bin/activate` |
| `adlab doctor` reports a missing module | On the controller `pip install -e ".[runner,tui]"`; to develop, `make setup` |
| `adlab doctor` says UNKNOWN about Proxmox or the gateway | Load the environment again: a new shell has none of it |
| `platform changes` fails in `adlab doctor` | Run again the command it names ([why](./command-line.md#when-a-change-of-the-platform-stops)) |
| `adlab-secrets` prints its usage during a deployment | Install `scripts/adlab-secrets.sh` again: the code is newer than the script |
| CI reports invalid manifests | Run `adlab validate` and fix the errors it lists |
