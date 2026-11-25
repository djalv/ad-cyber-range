# Terraform — provisioning layer

Terraform creates and removes VMs, disks, and network resources **declared** by the engine. It
does not track changes made inside a VM by the student, and it does not know the exercise's
expected answers.

- `modules/vm/` — a backend-agnostic VM description (role, image, CPU, RAM, disk, networks).
- `modules/network/` — run networks (bridges/VLANs on Proxmox; VPC/subnets/routes/SGs on AWS).
- `stacks/example-single/` — a minimal single-host example wiring the modules together.

## Conventions

- Every module has the standard layout: `main.tf`, `variables.tf`, `outputs.tf`, `versions.tf`;
  every variable and output has a `description`.
- Child modules (`modules/`) declare **minimum** versions; root stacks (`stacks/`) **pin**
  Terraform and provider versions and commit `.terraform.lock.hcl`. Proxmox uses
  [`bpg/proxmox`][bpg] (pinned with the first real resource, plan day 17).
- State is **per run**, with locking when more than one operator exists. State is marked
  sensitive, encrypted at rest, and **never** handed to the student.
- Resources carry an ownership tag/namespace per installation/run. The engine never removes VMs
  by a generic prefix search on a host that also holds permanent services.
- `*.tfvars` are git-ignored. Copy `stacks/example-single/example.tfvars` and fill locally.

> Status: **reference stubs** (M0). Real modules land with the Proxmox adapter in M1.

[bpg]: https://registry.terraform.io/providers/bpg/proxmox/latest/docs
