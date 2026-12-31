# ADR 0024 — A second Proxmox node, for capacity only

- **Status:** Proposed (plan day 87 confirms the hardware; day 92 accepts it with measurements)
- **Date:** 2026-11-29
- **Deciders:** Platform maintainer

## Context

The Basic profile ([ADR-0019](./0019-basic-profile-16gb.md)) runs everything on `pve01`, whose
board stops at 16 GB. After Proxmox, OPNsense, the controller and the margin, a scenario gets
10.15 GiB (measured on day 18). That leaves AD-08 (two Windows 11 workstations, 12.5 GB) and the
Intermediate level out. ADR-0019 says it gives way when a second host or the AWS backend arrives.

A second host is arriving: a laptop with a 6th-generation Intel Core i5 and **8 GB** of RAM
(details on plan day 87). Today's design assumes a single node in five places:

- **The lab bridge.** `vmbr1` has no physical port. A VM on another node could not reach
  OPNsense, the only gateway and the containment boundary (ADR-0007, ADR-0008).
- **Quorum.** A Proxmox cluster of two nodes loses quorum when either one stops. `pve01` would
  then refuse to start, stop or change any guest whenever the laptop is off.
- **Templates.** VM IDs are unique across a cluster, and a linked clone needs its template on
  the clone's own node, since `local-lvm` is not shared. The release templates (9001, 9011,
  9021) exist only on `pve01`.
- **Access.** Tokens, ACLs, the datacenter firewall and root's SSH keys live in `/etc/pve`,
  which a cluster shares.
- **Capacity.** The RAM budget and the engine's capacity check count one host.

## Considered alternatives

For the cluster:

- **Two separate Proxmox installations**, each with its own tokens: no cluster risk, but two
  endpoints, two sets of tokens and no shared pool. A run could not span them without the
  engine driving two providers.
- **A plain two-node cluster**: simple, but whenever either node stops, the other freezes.
- **A cluster with a QDevice** on a third machine: the textbook answer. There is no third
  always-on machine, and a QDevice on `pve01` itself would only be a more fragile extra vote.
- **A cluster where `pve01` holds two of three votes** (chosen).

For carrying the lab VLANs to the second node:

- **Tagged VLANs over the home switch**: lab frames would share the home LAN's wire, which
  needs a managed switch and a router that drops tagged frames. One misconfigured port mixes
  the lab with the home network.
- **Proxmox SDN with a VXLAN zone over the management network**: no new hardware, but VXLAN has
  no authentication. Any device on the home LAN could inject frames into the lab VLANs, lab
  traffic would cross the home LAN in clear, and moving OPNsense's NIC onto an SDN VNet
  re-opens the containment it was tested on.
- **VXLAN inside a WireGuard tunnel between the nodes**: encrypted, but more moving parts on
  the containment path than the problem needs.
- **A direct cable between the two nodes, carrying only the lab trunk** (chosen).

## Decision

1. **`pve02` is a capacity node.** It runs scenario VMs and nothing else: no OPNsense, no
   controller, no image builds, no permanent services. Its VMs route through OPNsense on
   `pve01` exactly like the ones there. It sits at 192.168.1.51 (`pve02.neto-lab.lan`, reserved
   in the router's DHCP), wired only, with Proxmox VE at `pve01`'s version.
2. **One cluster, `adlab`, where `pve01` keeps quorum alone.** Corosync runs over the management
   LAN, and `pve01` gets `quorum_votes: 2` (3 expected). With the laptop off, `pve01` works as
   today. With `pve01` off, `pve02` is not quorate and its guests cannot change, but without
   `pve01` there is no gateway, so no run could work anyway. No HA.
3. **The lab trunk is a dedicated cable**, from `pve01`'s unused onboard port (`nic0`) to a port
   on `pve02`. It becomes `vmbr1`'s only physical member on both nodes: VLAN-aware, with no host
   address of any kind on either side, and nothing else on the cable. The bridges keep their
   names on both nodes (`vmbr0` management, `vmbr1` lab), so a VM's configuration means the same
   on either.
4. **Templates are copied per node, with IDs that name the node.** 90xx stays `pve01`, where
   Packer builds. **91xx is the same release copied to `pve02`**: 9101, 9111 and 9121 for today's
   releases. Each copy is a full clone of the release, moved offline to `pve02` and made a
   template, recorded in `packer/BUILDS.md` next to its source. The `vm` module refuses a
   template that is not on the VM's node.
5. **A per-node budget, and runs that may span both nodes.** `pve01` keeps its 10.15 GiB.
   `pve02` gets its measured usable RAM, less Proxmox's own use and the same 10% margin (an
   estimate of 5 GiB, to be measured on day 92). Still one run at a time. Placement fills `pve01`
   first, and `pve02` takes what does not fit, workstations first. The engine's capacity check
   (plan day 33) checks each node.
6. **Access stays as it is, now cluster-wide.** The tokens' ACLs are paths (`/pool/adlab`,
   `/storage/local-lvm`, `/sdn/zones/localnetwork/vmbr1`), so they cover `pve02` with no new
   grant. The datacenter firewall applies to both nodes, and corosync is allowed between the two
   node addresses only.

## Consequences

- (+) AD-08 fits with two Windows 11 workstations: a DC, an app server and one workstation on
  `pve01` (8.5 GB), the other workstation on `pve02` (4 GB). Some Intermediate families, AD-09
  (11 GB) and AD-12 (13.5 GB), also fit on paper with a split; day 92's measurements decide.
- (+) Containment does not change shape: one gateway, one policy, and lab traffic between the
  nodes on a wire that touches nothing else.
- (+) With the laptop off, nothing changes for `pve01`, which keeps running the Basic profile.
- (−) `pve01` stays the single point of failure: the gateway, the controller and the quorum.
- (−) Every new release needs its `pve02` copy, or runs placed there fail at plan time. Templates
  also take disk on both nodes.
- (−) A cluster is harder to undo than a node. Back up `/etc/pve` first; removing `pve02` follows
  Proxmox's node removal procedure, never a reinstall of `pve01`.
- (−) Joining makes root SSH work between the nodes, and any key in the shared `authorized_keys`
  (the agent's included) reaches `pve02` too. That is deliberate and recorded.
- (−) A laptop as a server: its CPU is likely 2 cores / 4 threads, it can overheat under load,
  and it must be told to ignore its lid. Its battery is a short UPS.
- Gates: G2 gains `pve02`'s management address as a negative target. G2d (no host address on
  `vmbr1`) applies to both nodes, and G2 is re-run from a probe on `pve02` before any run uses
  it. N-01 is retested after the cluster forms.
- Plan: days 87–92 (milestone "M2-N — Second node"), before AD-08 in the plan and done when
  the laptop arrives. This is the first step of the roadmap's portability milestone M2 (a single
  multi-node cluster).

## Update — 2026-12-31 (a third node)

A desktop with 16 GB will join after the laptop. [ADR-0040](./0040-a-third-node.md) (proposed) keeps this design and
changes three things when it arrives: pve01 holds three of five votes, a second direct cable goes from pve01 to
pve03, and placement packs a run over three nodes. Plan days 87 to 92 do not change.
