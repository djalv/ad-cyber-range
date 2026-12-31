# ADR 0040 — A third node, and three votes for pve01

- **Status:** Proposed; accepted with its measurements (plan days 370 to 372)
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

The maintainer is building a new PC, and the current one joins the cluster: an Intel Core i7-4790 (4 cores, 8
threads) with 16 GB of DDR3. ADR-0024 designed the cluster for two nodes, and three of its answers do not carry
over:

- **Quorum.** pve01 holds two of three votes. With a third node there are four, quorum is three, and pve01 alone
  would lose it.
- **The lab trunk** is a cable between two machines, and pve01's only free port takes it.
- **Placement** fills pve01 and gives the rest to pve02.

With US$ 20 a month for the cloud (ADR-0037), these 16 GB decide whether the upper levels run at all: they take
the lab from about 15 GB to 27 GB. With the sizes measured so far, and estimates for SQL Server, MECM and the
collector, every family but AD-31 and AD-32 fits.

## Considered alternatives

- **The desktop instead of the laptop**, keeping two nodes. Simpler, and it holds most families up to about 21 GB.
  But the laptop is needed first, for AD-08, and AD-20, AD-31 and AD-32 need the three.
- **Moving the gateway and the controller to the desktop**, the faster machine. It would redo the containment that
  is tested, to gain nothing for the exercises: they wait for memory, not for the processor.
- **One vote each.** The usual three-node cluster, and pve01 would freeze whenever the other two are off, which is
  how the lab spends most of its time.
- **A small switch for the lab trunk.** One port less on pve01, but one more device on the containment path, with
  free ports where the home network could be plugged by mistake.
- **A cable from pve02 to pve03.** pve03 would depend on pve02 being on.

## Decision

1. **`pve03` is a capacity node**, like pve02 (ADR-0024): scenario machines and nothing else, at 192.168.1.52,
   wired only. It is on only for the runs that need it.
2. **pve01 gets `quorum_votes: 3`**, of five. It keeps quorum alone, and the other two cannot reach it without
   pve01. Nothing works without pve01 anyway, since the gateway is there. No HA.
3. **A second direct cable, from pve01 to pve03**, on one more port of pve01. Both cables are members of pve01's
   `vmbr1`, with no address on either side. pve02 and pve03 are never cabled to each other, so there is no loop.
4. **Templates** are copied as 92xx.
5. **Placement packs the run VM by VM, the largest first**, over the nodes that are on, and the plan says which
   ones it needs. Memory is counted per node: 27 GB in three pieces is not 27 GB.
6. **If this desktop hosts the student station**, its Kali VM moves to the new PC before the disk is wiped, and the
   student's WireGuard peer is issued again.

| Node | Processor | RAM | For a run |
|---|---|---|---|
| pve01 | i5-4690, 4 threads | 16 GB, the board's maximum | 10.15 GB, measured |
| pve02 | laptop i5, 6th generation | 8 GB | about 5 GB, estimated |
| pve03 | i7-4790, 8 threads | 16 GB | about 12.1 GB, estimated |

## Consequences

- (+) AD-24 to AD-30 and AD-20 fit at home on paper, with 17 to 26 GB. AD-20 is tight, and MECM may need more.
- (+) The [processor takes 32 GB](https://www.intel.com/content/www/us/en/products/sku/80806/x/specifications.html).
  If the board does too, two more modules put every family at home, AD-32 included, and the cloud is optional.
- (−) pve01 needs one more wired port, and pve03 needs two.
- (−) A run of three nodes needs three machines on. The desktop draws more than the laptop.
- (−) Forum advice is against uneven votes, because they hide the loss of nodes. Here that is the intention: only
  pve01 matters, and there is no HA to mislead.
- (−) Every release needs one more copy of its templates.
- It waits for the new PC. The Intermediate level and the lean CRTE labs do not need it.
- Gates: G2 from a probe on pve03, G2d on the three nodes, and pve03's management address as a negative target.
