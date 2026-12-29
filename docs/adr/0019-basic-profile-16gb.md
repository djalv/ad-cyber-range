# ADR 0019 — The Basic profile (16 GB host)

- **Status:** Accepted
- **Date:** 2026-11-26
- **Deciders:** Platform maintainer

## Context

The first lab runs on hardware the maintainer already owns, measured on plan day 1 with
`scripts/host-inventory.sh`:

| Machine | Role | CPU | RAM | Storage | Network |
|---|---|---|---|---|---|
| Dedicated server (3GREEN H81C-3G board), Proxmox VE 9.2 already installed | OPNsense, the controller and every lab VM | i5-4690, 4 cores / 4 threads, VT-x, VT-d | 2 × 8 GB, 15.5 GiB usable; **board maximum 16 GB** | 240 GB SATA SSD: 64 GiB system (ext4), 130 GiB LVM-thin for VMs | 1 Gb/s USB adapter (bridge port); onboard 1 Gb/s port unused |
| Acer Aspire A515-51 laptop | Student station: Kali in dual boot next to the development OS | i5-7200U, 2 cores / 4 threads | 7.6 GiB | 256 GB NVMe (development OS, encrypted) + 1 TB HDD (Kali) | 1 Gb/s Ethernet |
| Windows PC | Optional second development machine | — | — | — | — |

Proxmox itself used 1.8 GiB with every VM stopped. The specification sizes a domain controller
at 2–4 GB, a member server at 4–8 GB and a Windows 11 workstation at 4 GB or more, and forbids
relying on swap or memory ballooning (spec §7). It lets the controller share the host at the
16 GB minimum, as long as it stays segregated from the lab (spec §12.1).

## Considered alternatives

- **Controller on the laptop, next to Kali.** Saves host RAM, but puts admin tokens, Terraform
  state and the Blind/Exam answer key on the attacker's machine, which breaks ADR-0008 and
  ADR-0018 and spoils the training.
- **Controller as a VM on the host.** Strong isolation, but 1–1.5 GB of RAM pushes AD-03 out of
  the budget.
- **Controller installed on the Proxmox host itself.** No RAM cost, but tooling on the
  hypervisor complicates upgrades and widens what a mistake can reach.
- **Servers sized to the specification (4–8 GB members, Desktop Experience).** Faithful, but
  AD-01 alone would exceed the budget, and this board cannot take more than 16 GB.
- **The AWS backend now (ADR-0004).** Unlimited sizing, but recurring cost and an exposed
  control plane to secure before any training.
- **A constrained Basic profile, controller in an LXC container on the host** (chosen).

## Decision

The server runs the **Basic profile**:

1. **One scenario instance at a time.** No blue-green, no multi-run: `adlab plan` rejects a
   second instance, and `reset` recreates in place (ADR-0013).
2. **Fundamental scenarios only** (AD-01 to AD-08).
3. **Lean templates.** Servers run Windows Server 2022 **Core**: 2 GB for a DC or member,
   2.5 GB for an IIS/SMB server. Windows 11 workstations get 4 GB, their stable minimum.
4. **No telemetry stack.** LAB-TELEMETRY and any SIEM stay off.
5. **The controller is an unprivileged LXC container** (`adlab-ctl`, Debian 13, 0.5 GB) on the
   management network, never attached to a lab VLAN. It holds `adlab`, Terraform, Packer,
   Ansible, the tokens and the state, and reaches the lab only through OPNsense (its WireGuard
   admin peer). The development machines only push code; the controller pulls it with a
   read-only deploy key.
6. **The laptop is only the student station.** Kali runs natively on its own disk and reaches
   the lab through the student WireGuard peer, like any client would.
7. **Memory accounting from measurements, without tricks.** The budget starts from the usable
   15.5 GiB and the measured 1.8 GiB Proxmox overhead, and assumes no swap, no ballooning and
   no KSM savings. Storage stays LVM-thin on ext4; ZFS's ARC would compete with the VMs.
8. **Nothing else runs during a scenario.** Non-lab VMs on the host (the existing Omarchy VM)
   stay stopped while a run is up, and the preflight treats a running one as a capacity error.

Taking Proxmox (1.8 GiB), OPNsense (1.5), the controller (0.5) and a 10% margin (1.55) from
15.5 GiB leaves **10.15 GiB** for a scenario. The numbers live in the "RAM budget" sheet of the
daily plan, and the engine's plan compiler (plan day 33) enforces the same arithmetic.

## Consequences

- (+) AD-01, AD-02 and AD-04 to AD-07 fit with 1.65–2.15 GiB of headroom, on hardware already
  owned.
- (+) The student's tools and the lab's administration live on different machines, so the
  containment gates test the path a real attacker would take, and Blind mode stays blind.
- (−) **AD-03 fits with only 0.15 GiB to spare.** Plan day 18 measures real usage with KSM on;
  if it does not hold, AD-03's two Core members drop to 1.75 GB each (the family needs both).
- (−) AD-08 needs a decision on plan day 92: two Windows 11 workstations do not fit, and plan B
  (two WS2022 Desktop) is 0.35 GiB short; 2.75 GB per workstation would fit.
- (−) **Storage is the tightest resource.** The 240 GB SSD is below the 250 GB the inventory
  asks for: templates and linked clones share a 130 GiB thin pool with the existing VMs, and
  ISOs share 64 GiB with the system. Templates stay few, long-lived snapshots are avoided, and
  a second SSD on a free SATA port is the cheapest upgrade.
- (−) The CPU has 4 threads and no Hyper-Threading: AD-03 with OPNsense and the controller asks
  for about 11 vCPUs (2.75:1 overcommit). Acceptable for a lab; watch it on day 18.
- (−) The bridge runs on a USB network adapter; if it proves unstable under load, move vmbr0 to
  the onboard port.
- (−) The board tops out at 16 GB, so the Intermediate level (AD-09 onward) needs another host
  or the AWS backend; this ADR is superseded when either arrives.
- (−) The controller shares a host with the lab: day 37 adds it to the destinations the lab must
  not reach, and the kill switch (G2e) is tested by stopping the container.
- Gates: G0 (contract) reserves capacity against this profile's budget; G2 gains the controller
  as a negative target.

## Update — 2026-11-29 (plan day 18)

A domain controller, a member and a Windows 11 workstation were measured
([capacity.md](../capacity.md)). The decision stands, and the budget's numbers do not change:

- **Allocation is the real cost.** Each Windows VM was resident for its whole allocation within
  12 MiB, so the budget, which adds up allocations, matches the host.
- **AD-03 holds**, with its 0.15 GiB of headroom on paper. In the guests, a fresh domain
  controller used 1.1–1.26 GiB of its 2 GB and a member under 0.9 GiB, so the members keep 2 GB.
  The 1.75 GB fallback stays available. On the host, Proxmox used 1.5 GiB, not the budgeted 1.8,
  and a full AD-03 would push memory low enough for `ksmtuned` to start KSM. Forced on, KSM saved
  about 1 GiB with three VMs. Both stay out of the arithmetic as unbudgeted cushions; the AD-03
  pilot (plan day 43) measures the whole scenario.
- **AD-08 is unchanged.** Two 4 GB workstations do not fit. A workstation used up to 2.25 GiB
  while Defender scanned after its first boot, so 2.75 GB would leave about 0.5 GiB at that
  peak. The plan day 92 decision should weigh that against plan B.
- **CPU**: ten vCPUs on four threads idled at about 44% busy, mostly the workstation's first-boot
  scan.

## Update — 2026-11-29 (a second node)

A laptop with 8 GB will join `pve01` as a capacity node. [ADR-0024](./0024-second-node-capacity-cluster.md)
(proposed) keeps this profile on `pve01` unchanged and adds a per-node budget, a cluster where
`pve01` holds the quorum, a direct cable for the lab trunk and per-node template copies. Plan
days 87–92 build it, and AD-08's decision is taken with its measurements (day 92).

## Update — 2026-12-29 (plan day 43)

AD-03 ran whole on `pve01`, from nothing to READY and down again ([capacity.md](../capacity.md)). The host kept
at least 1.7 GiB available without counting on KSM, and used no swap. The members keep 2 GB and the
workstation 4 GB; the 1.75 GB fallback was not needed and stays available.

## Update — 2026-12-24 (the student station is a Kali VM)

The maintainer runs the student station as a **Kali VM on the Windows PC** instead of a native
dual boot on the laptop (plan day 12). The containment model is unchanged: it reaches the lab only
through the WireGuard `student` peer and holds no administrative credential (ADR-0008/0018). The
Windows PC's VM uses a bridged NIC on the home LAN to reach the gateway's WAN (UDP 51820). This
was proven on 2026-12-24: the Kali peer reaches the run's targets and nothing else (G2b, see
`docs/acceptance/AD-01-manual-pilot.md`).
