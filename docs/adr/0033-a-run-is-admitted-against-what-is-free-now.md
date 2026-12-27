# ADR 0033 — A run is admitted against what is free now

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

Until now a run was compared only with the memory the installation file declares, whatever else was
running on the host, and its disks were compared with nothing. Both matter: a host that runs out of
memory swaps or kills a VM, and a thin pool that fills up damages every VM on it at once, the gateway
included ([ADR-0019](./0019-basic-profile-16gb.md)).

The plan (day 48) asked to set aside every linked clone's **full** disk size. AD-01's three disks are
174 GiB and `pve01`'s whole pool is 130: with that rule no run would ever be admitted here. Over the last
month, in every cycle of three VMs, the pool never grew by more than **13.3 GiB**
([capacity](../capacity.md)): a clone shares the template's blocks and has no Internet to download from.

## Considered alternatives

- **Full disk sizes.** Never wrong, and useless on this host.
- **No reservation, only an alarm.** It speaks when the pool is filling, with the VMs already there.
- **Trust the declared budget when the host's memory cannot be read.** The run would be admitted exactly
  when nobody knows what else is running.

## Decision

1. Before anything is created, `deploy`, `reset`, `next` and `deploy --resume` ask the provider what each
   node can give **now**, and refuse a run that does not fit, naming the node, the resource and the amount.
   The declared budget still holds too: a guest that is stopped now may start later.
2. **Memory:** the run's VMs must fit in what is available, less a tenth of the node's memory.
3. **Storage:** 9 GiB are set aside for each disk, twice the average that was measured, and never more than
   the disk's own size. After that, 20% of the storage must be free. Both are the installation's choice
   (`resources.storage_policy`), and `growth_gb: 64` brings back the plan's rule.
4. What a run was given, and what was free before it, is written in its record when it is PLANNED and holds
   until it is DESTROYED, which is only after gate G6. A run that takes another's place counts what the
   other gives back: at most its reservation, and at most what the node has lost since.
5. **If nobody can tell what is free, the run is refused.** `adlab plan`, which creates nothing, says
   "unknown" instead. `adlab catalog` answers for the installation, not for this moment.

## Consequences

- (+) A run that would not fit is refused before the old one is destroyed.
- (−) The provider's token needs `Sys.Audit` on the node, which reads more than its memory
  ([the account](../guides/proxmox-automation-account.md)). **Without it nothing can be deployed.**
- (−) 9 GiB is a measurement, not a limit. A student who fills a VM's disk can pass it: the free 20% is the
  margin, and `adlab doctor` warns when less is left.
- (−) What the old run gives back is an upper bound. If something else filled the storage since, a reset can
  destroy the old run and then refuse the new one, before creating it.
- (−) Snapshots are not counted: the engine takes none, because a reset recreates the run (`reset_strategy:
  recreate`).
