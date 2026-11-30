# Terraform — provisioning layer

Terraform creates and removes VMs, disks, and network resources **declared** by the engine. It
does not track changes made inside a VM by the student, and it does not know the exercise's
expected answers.

- `modules/vm/` — one lab VM on Proxmox ([`bpg/proxmox`][bpg]), described below.
- `modules/network/` — run networks (reference stub; the VLANs exist on OPNsense since day 8).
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
outside the lab, a search domain outside `.test`, and host names over 15 characters. `terraform test` in `modules/vm/` checks them
against a mocked provider, in CI too.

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
- State is **per run**, with locking when more than one operator exists. State is marked
  sensitive, kept out of the repository, and **never** handed to the student. It holds the
  cloud-init password in clear text.
- Resources carry an ownership tag/namespace per installation/run. The engine never removes VMs
  by a generic prefix search on a host that also holds permanent services.
- `*.tfvars` are git-ignored. Copy `stacks/example-single/example.tfvars` and fill locally.

[bpg]: https://registry.terraform.io/providers/bpg/proxmox/latest/docs
