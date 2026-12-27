# Terraform — provisioning layer

Terraform creates and removes VMs, disks, and network resources **declared** by the engine. It
does not track changes made inside a VM by the student, and it does not know the exercise's
expected answers.

- `modules/vm/` — one lab VM on Proxmox ([`bpg/proxmox`][bpg]), described below.
- `modules/network/` — run networks (reference stub; the VLANs exist on OPNsense since day 8).
- `stacks/run/` — one run: every VM of a JSON definition, with the run's own state (below).
- `stacks/gateway/` — the permanent gateway's VM, in a state of its own that no run command reads:
  [how to use it](../networking/opnsense/README.md#a-new-gateway-from-the-image).
- `stacks/example-single/` — the `vm` module's smoke test: one Linux probe on VLAN 30.

## The `vm` module

A **linked clone** of an approved release template (`packer/BUILDS.md`) into the `adlab` pool:

| Setting | Value |
|---|---|
| CPU, RAM | `cores` on one socket, type `x86-64-v2-AES`; `memory_mb` dedicated, **no ballooning** |
| Disk | the template's `scsi0`, grown to `disk_gb` (it can only grow) |
| NIC | one, on `vmbr1` in `vlan_id` (10, 20, 30, 40 or 50); no Proxmox firewall, OPNsense filters |
| Cloud-init | `ipv4_address` (must sit in `10.29.<vlan_id>.0/24`), gateway `.1`, DNS (the gateway unless `dns_servers` is set) and a search domain under `.test`, never the host's, host name = `name`, optional `password` and SSH keys |
| Format | `os_family = "windows"`: a config drive (`configdrive2`), the only source cloudbase-init reads. `linux`: NoCloud, because cloud-init 25 rejects Proxmox's config drive |
| Tags | `adlab`, `run-<run_id>`, `role-<role>`: cleanup reconciles by them |
| Other | QEMU guest agent on, but Terraform never waits for it (see below); `on_boot` off; destroy stops the VM at once |

Outputs: `vm_id`, `name`, `ip`, `mac`, `role`, `tags`.

Variable validations refuse an address outside the VLAN's /24 (or `.0`, `.1`, `.255`), a VLAN
outside ADR-0020, a template's base (9000, 9010, ...) or a VM ID outside 1000-8999, DNS servers
outside the lab, a search domain outside `.test`, and host names over 15 characters. `terraform test` in
`modules/vm/` checks them against a mocked provider, in CI too.

On Windows, cloudbase-init applies the address, gateway and name servers but not the search
domain: a fresh clone has no DNS suffix at all until it joins the domain (seen on day 19).

Terraform does not wait for the guest. With the agent on, the provider would wait up to 15 minutes
on **every** refresh of a running VM whose guest reports no routable address, `destroy` included,
and then only warn: on day 17 a probe whose cloud-init had failed came out of `apply` "complete".
So `apply` ends when the VM is started, and the configuration layer checks readiness by connecting
to `ip` (Ansible, plan day 20).

The token is the only credential: no resource needs SSH to the host. BIOS, machine type, EFI disk,
TPM and SCSI controller come from the template; for a clone the provider neither sets nor reads
them back while they stay at its defaults. Day 18 confirmed it with two WS2022 clones and a
Windows 11 clone: OVMF, q35, the EFI disk and the TPM were inherited, and a second plan showed no
changes.

## A run: `stacks/run/`

A run is a JSON definition: `run_id`, `dns_domain`, optional `dns_servers`, and `vms`, a map keyed
by host name whose entries are the `vm` module's inputs (`role`, `vm_id`, `template_vm_id`,
`os_family`, `vlan_id`, `ipv4_address`, `memory_mb`, `disk_gb`, optional `cores` and `node_name`).
[`examples/ad-01.tfvars.json`](stacks/run/examples/ad-01.tfvars.json) is AD-01 written by hand: a
domain controller, an application server and a workstation, 8.5 GiB. `adlab plan
AD-01 --out DIR` compiles the same definition from the scenario's manifest, its `family.yaml` and
your installation file; only the addresses differ, because they come from the seed.

The stack adds one thing to the module: a **bootstrap password per VM** (`random_password`), the
account cloud-init sets (the local Administrator on Windows). Each VM gets its own, so one dumped
hash opens no other machine. It is never shown; it lives only in the run's state, which holds the
cloud-init password anyway, and the configuration layer reads it from the sensitive output
`bootstrap_passwords` (plan day 20). `adlab deploy` replaces them right after the first boot and
removes the cloud-init drive that carried them, so the module ignores later changes to
`initialization` ([ADR-0026](../docs/adr/0026-deployment-checkpoints-and-host-takeover.md)).

`adlab deploy` drives this stack itself. `run.sh` does the same by hand.

[`run.sh`](stacks/run/run.sh) keeps each run apart, in `~/.local/share/adlab/runs/<run_id>/`
(mode 0700, files 0600): the definition (`run.auto.tfvars.json`), the state, the saved plan and the
provider data (`TF_DATA_DIR`), so two runs never share a backend. Every change is a saved plan, a
summary for the operator from `terraform show -json`, then `apply` of exactly that plan:

```bash
cd /root/ad-cyber-range
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
S=terraform/stacks/run
$S/run.sh new lab-local-01-ad01-0001 $S/examples/ad-01.tfvars.json
$S/run.sh plan lab-local-01-ad01-0001             # summary: action, VM, role, node, VLAN, address, RAM
$S/run.sh apply lab-local-01-ad01-0001            # applies the saved plan, then deletes it
$S/run.sh output lab-local-01-ad01-0001           # VM IDs, roles, addresses, MACs; no secret
$S/run.sh inventory lab-local-01-ad01-0001        # Ansible inventory + credentials (ansible/README.md)
$S/run.sh plan lab-local-01-ad01-0001 --destroy   # the same flow takes it down
$S/run.sh apply lab-local-01-ad01-0001
```

```text
action   vm_id  name            role         node   vlan  address          vCPU RAM MiB
create    1001  dc01            dc           pve01    30  10.29.30.10/24      2    2048
create    1002  app01           app          pve01    20  10.29.20.10/24      2    2560
create    1003  ws01            workstation  pve01    10  10.29.10.10/24      2    4096
VMs: 3 to create
RAM of the run after this plan: 8704 MiB (8.50 GiB)
Other resources: 3 to create
```

When an apply leaves the state empty, `run.sh` deletes the state's backup, the Ansible files, the
run's `secrets/` and the scenario's own secrets (`<scenario>-secrets.yml`), which would
still hold the run's secrets. On day 19, AD-01 came up in 9 seconds (the guests then take 1–3 minutes
to finish their first boot), a second plan showed no change, and the destruction took 5 seconds
and left nothing in the pool.

## Run the smoke test

On the controller, from the repository clone:

```bash
cd /root/ad-cyber-range/terraform/stacks/example-single
set -a; . /root/ad-cyber-range/.env; set +a   # PROXMOX_VE_ENDPOINT
eval "$(adlab-secrets env)"                   # PROXMOX_VE_API_TOKEN (adlab@pve!terraform)
umask 077; mkdir -p /run/adlab/tf             # tmpfs: the state and the plan hold the password
terraform init -backend-config="path=/run/adlab/tf/example-single.tfstate"
# A throwaway password, never echoed. It stays in a 0600 file on tmpfs for the test's length, so
# the second plan gets the same value.
openssl rand -base64 24 >/run/adlab/tf/password
export TF_VAR_password="$(cat /run/adlab/tf/password)"
terraform plan -var-file=example.tfvars -out=/run/adlab/tf/example-single.plan
terraform apply /run/adlab/tf/example-single.plan
terraform plan -var-file=example.tfvars       # must say "No changes"
terraform destroy -var-file=example.tfvars
rm -rf /run/adlab/tf
```

## Conventions

- Every module has the standard layout: `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`;
  every variable and output has a `description`.
- Child modules (`modules/`) declare **minimum** versions; root stacks (`stacks/`) **pin**
  Terraform and provider versions and commit `.terraform.lock.hcl`. `bpg/proxmox` is pinned at
  **0.124.0** since plan day 17.
- State is **per run** (`stacks/run/run.sh`), with locking when more than one operator exists.
  State is marked sensitive, kept out of the repository, and **never** handed to the student. It
  holds the cloud-init passwords in clear text.
- Resources carry an ownership tag/namespace per installation/run. The engine never removes VMs
  by a generic prefix search on a host that also holds permanent services.
- `*.tfvars` and `*.tfvars.json` are git-ignored, except the examples. A run's definition lives
  in its directory, outside the repository.

[bpg]: https://registry.terraform.io/providers/bpg/proxmox/latest/docs
