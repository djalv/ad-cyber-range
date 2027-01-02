# Support matrix and sizing

> Third-party components are **implementation references**; nothing guarantees that their
> current versions work together. This matrix must be **built and confirmed in real pilots**
> before an installer is published. MECM, SQL Server and telemetry profiles may exceed the
> ranges below.

## Host requirements

| Resource | Local minimum (MVP) | Local recommended |
|---|---|---|
| x86-64 CPU | 4 cores / 8 threads; VT-x or AMD-V | 8–16 cores / 16–32 threads |
| Physical RAM | 16 GB (32 GB preferred) | 64 GB; 96–128 GB for specialist scenarios |
| Usable storage | 250 GB SSD; linked clones | 1 TB SSD/NVMe; 2 TB for blue-green |
| Physical network | 1 GbE, an isolated VLAN or bridge | 1 GbE or more; separate management network |
| Student workstation | VPN client plus a Linux VM; 8 GB if local | 16 GB RAM; an isolated local or remote Linux/Kali VM |
| Software | A supported Proxmox VE, Terraform, Ansible, Packer | The same, with pinned versions, Git, CI and backups |

## Sizing by level

| Level / catalog | VMs | Scenario RAM | Suggested host RAM | Suggested usable disk |
|---|---|---|---|---|
| Fundamental (AD-01–08) | 3–4 | 8–14 GB | 24–32 GB | 250–400 GB |
| Intermediate (AD-09–16) | 4–5 | 14–24 GB | 32–48 GB | 400–600 GB |
| Advanced (AD-17–24) | 5–7 | 24–40 GB | 48–64 GB | 600 GB–1 TB |
| Specialist (AD-25–32) | 7–12 | 32–64+ GB | 96–128 GB | 1–2 TB |
| CRTE track (AD-33–42) | 2–4 | 4–10 GB | 16 GB | 250 GB |

## Starting budget per role

| Role | vCPU | RAM | Initial disk |
|---|---|---|---|
| Domain controller / DNS (Windows Server) | 2 | 2–4 GB | 50–80 GB |
| Member server or Windows workstation | 2–4 | 4–8 GB | 60–100 GB |
| SQL Server / MECM / heavy application | 4–8 | 8–16+ GB | 100–200+ GB |
| Linux / external gateway | 1–2 | 1–4 GB | 16–40 GB |
| IaC controller / training workstation | 2–4 | 2–4 GB each | 30–80 GB each |
| Telemetry collector | 4 | 8–16+ GB | 100–250+ GB |

Keep **20% free storage** as the initial, configurable policy. The scheduler must reject a plan
when any single VM does not fit on one node, even if the aggregate capacity would be enough.

## Backends

| Mode | Model | Admission condition |
|---|---|---|
| Single | One run on one host or cluster | Per-node capacity and an available lab network |
| Distributed | One run across N clusters or nodes | Per-VM capacity and private connectivity between sites |
| Blue-green | Two runs side by side | Resources for both, separate networks and state |
| Multi-run | Several exercises | Quotas, isolation between runs, a mandatory pilot |

## AWS (native EC2 backend)

| Component | Minimum / pilot profile | Recommended profile |
|---|---|---|
| Windows EC2 | 2 vCPU / 4 GB | 2–4 vCPU / 4–8 GB; 8–16+ GB for heavy services |
| Linux EC2 | 1–2 vCPU / 1–2 GB | 2–4 vCPU / 4 GB |
| EBS | gp3; 50–80 GB per Windows instance | 60–120 GB; more for data |
| Topology | One VPC per run; one AZ | One VPC per run; multi-AZ only if the scenario needs it |
| Account and control | A dedicated AWS account with restricted IAM | An account isolated from production, with quotas and an audit trail |

Vulnerable machines live in **private** subnets with no public IP and no default route; the
VPN endpoint or gateway is the only way in. IMDS is disabled where compatible, and where it is
needed it requires **IMDSv2**, with no privileged IAM profile attached to vulnerable instances.
AWS use must follow the current security-testing policy, including the restrictions on denial
of service and on third-party assets.

The backend is planned, not built. It will take only what does not fit at home, with Windows on
Spot instances, at most US$ 20 a month, and no Windows client
([ADR-0037](./adr/0037-home-first-and-a-cheap-cloud.md)).

## Microsoft cloud services (AD-41 and AD-42, planned)

| Service | Used by | Needs |
|---|---|---|
| Microsoft Entra ID Free, in a tenant of the lab alone | AD-42 | An Azure free account opened by the maintainer; Entra Connect Sync on a server with Desktop Experience and 6 GB |
| Defender for Servers Plan 1 | The servers of AD-41 | The same subscription; without it, the run uses the local profile |

Both go through the controlled egress and nothing else does
([ADR-0039](./adr/0039-controlled-egress-tenant-and-sensor.md)).

## Tested versions

What the lab actually runs, recorded as each component is installed. The hardware is in
[ADR-0019](./adr/0019-basic-profile-16gb.md).

| Component | Version | Recorded | Notes |
|---|---|---|---|
| Proxmox VE (`proxmox-ve` / `pve-manager`) | 9.3.0 / 9.3.1 | 2026-11-26, day 5 | no-subscription repository; ext4 + LVM-thin, no ZFS. Before 9 the lab does not work: `VM.GuestAgent.Audit` is missing |
| Kernel | 7.0.14-30-pve | 2026-11-26, day 5 | |
| Debian | 13.8 (trixie) | 2026-11-26, day 5 | |
| QEMU (`pve-qemu-kvm`) / `qemu-server` | 11.1.3-4 / 9.2.24 | 2026-11-26, day 5 | |
| LXC (`lxc-pve`) | 7.0.0-2 | 2026-11-26, day 5 | for the controller container (day 6) |
| `pve-firewall` / `ifupdown2` | 6.0.9 / 3.3.0-1+pmx14 | 2026-11-26, day 5 | |
| OPNsense (VM 201) | 26.1.6_2 (FreeBSD 14.3) | 2026-11-28, day 8 | DVD 26.1.6 installer, UFS |
| OPNsense for a new gateway | 26.1.6 nano image, comes up as 26.1.6_2 | 2026-12-27, day 51 | rehearsed, signature checked with the 26.1 key |
| WireGuard on OPNsense | FreeBSD 14.3 kernel `if_wg`, OPNsense core | 2026-11-28, day 10 | instance `adlab` (`wg0`) |
| WireGuard on the host | `wireguard` module of kernel 7.0.14-30-pve | 2026-11-28, day 10 | loaded at boot, for the controller's container |
| Alpine Linux, the first G2 probes (VMs 208 and 209, removed 2026-12-28) | 3.24.4 virt (kernel 6.18.60), BusyBox 1.37.0 | 2026-11-28, day 9 | live ISO, no disk, serial console |

## Image templates

What scenarios clone, one immutable revision per VM ID (plan days 13–16). Each revision's media,
updates, hashes and tests are in [`packer/BUILDS.md`](../packer/BUILDS.md). These are the reference installation's:
`adlab images list` shows your own.

| Template | VM | OS and build | Built | Evaluation and activation |
|---|---|---|---|---|
| `tpl-ws2022-core-r001` | 9001 | Windows Server 2022 Standard Core (evaluation), 20348.5870 | 2026-11-29 | Clones start in a **10-day** activation grace (the lab is offline); a run is shorter, and every run starts from new clones |
| `tpl-win11-ent-r001` | 9011 | Windows 11 Enterprise 26H2 (evaluation), 26300.9974 | 2026-11-29 | Clones keep the build's activation: licensed until **2027-02-26**; rebuild before then |
| `tpl-probe-debian-r001` | 9021 | Debian 13 genericcloud 20261123-2671 | 2026-11-29 | None |

The Windows templates are released from updated bases that runs never clone: 9000
`tpl-ws2022-core-base` and 9010 `tpl-win11-ent-base`. All Windows images use virtio-win 0.1.285
and cloudbase-init 1.1.9. Windows 11 has a vTPM 2.0 and Secure Boot, with its CPU check bypassed:
the host's CPU is not on Windows 11's list.

On the controller (`adlab-ctl`, LXC 200, Debian 13.8):

| Tool | Version | Recorded | Notes |
|---|---|---|---|
| Terraform | 1.9.5 | 2026-11-26, day 7 | = CI; HashiCorp zip, SHA256SUMS signature and checksum verified |
| Terraform provider `bpg/proxmox` | 0.124.0 | 2026-11-29, day 17 | pinned in `terraform/stacks/*/versions.tf` with a committed lock file; the module requires at least this version |
| Packer | 1.11.2 | 2026-11-26, day 7 | = CI; verified the same way |
| Packer plugin `hashicorp/proxmox` | 1.2.4 | 2026-11-28, day 13 | pinned in `packer/windows-server/`; installed by `packer init` |
| xorriso | 1.5.6 | 2026-11-28, day 13 | Debian package; Packer builds its answer-file CDs with it |
| Packer plugin `rgl/windows-update` | 0.18.6 | 2026-11-29, day 14 | pinned in `packer/windows-server/` |
| pywinrm | 0.5.0 | 2026-11-29, day 14 | injected into the ansible-core pipx environment (WinRM for Ansible and tests) |
| ansible-core | 2.22.0 | 2026-11-26, day 7 | pipx |
| Collections | `microsoft.ad` 1.12.1, `ansible.windows` 2.8.0, `community.general` 10.7.9 | 2026-11-26, day 7 | from `ansible/collections/requirements.yml` |
| Python | 3.13.5 | 2026-11-26, day 7 | the repository's virtualenv (`make setup`) |
| age / wireguard-tools / git / jq | 1.2.1 / 1.0.20210914 / 2.47.3 / 1.7 | 2026-11-26, day 7 | Debian packages |
