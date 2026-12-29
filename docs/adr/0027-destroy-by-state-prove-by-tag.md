# ADR 0027 — A run is destroyed through its state and proven gone by its tag

- **Status:** Accepted
- **Date:** 2026-12-27
- **Deciders:** Platform maintainer

## Context

`adlab destroy` (plan day 35) deletes VMs on a host that also runs permanent services: the OPNsense
gateway, the controller, the templates and personal machines. The specification (§2.4) forbids
finding what to delete by a name prefix, and asks for a proof that nothing is left (gate G6).

Three facts, measured on `pve01`, shape the answer:

- **VM ids are used again.** Every AD-01 run is 1001 to 1003, so the state of an old run may name a
  VM that a newer one created.
- **Ctrl+C is safe, a killed engine is not.** Interrupted 0.7 s and 3 s after the first clone
  started, Terraform finished the clones and saved its state, and `destroy` removed all three VMs.
  With `kill -9` on the engine, Terraform lost its output pipe and died without saving: three
  running VMs that no state names.
- **Proxmox hides what a token has no rights on, without an error.** The token's rights come from
  the `adlab` pool. A disk whose VM is gone is in no pool: with such a disk on the storage, the
  token's list came back empty.

## Considered alternatives

- **Delete every VM with the run's tag.** One rule, and it covers the killed engine. It also turns a
  tag, which anyone who edits a VM can write, into an order to delete.
- **Trust Terraform's exit code.** It says nothing about what the state does not name.
- **Delete through the state, then look for the tag and report (chosen).**

For what the token cannot see:

- **Grant `Datastore.Allocate` on the storage.** It would list everything, and could delete the
  gateway's disk.
- **Refuse to call a run destroyed until the grant below exists.** Every run would stay FAILED over
  a disk that Proxmox already deletes with its VM.
- **Ask the API what it hides, and say so (chosen).**

## Decision

1. Only Terraform deletes, and only what is in the run's own state. The engine deletes nothing it
   finds by looking.
2. Before anything is deleted, every VM the state names must carry the tag `run-<id>`. If one does
   not, the destruction stops and nothing is touched.
3. Afterwards the engine looks for leftovers: any VM with the run's tag, and anything at one of its
   ids that carries no run's tag, since a clone is tagged only after it is made. Whether an id is
   taken is asked for each one, which Proxmox answers for VMs the token cannot see too.
4. A leftover is reported and recorded, the run becomes FAILED, and no other run may start. The
   operator removes it by hand and runs `adlab destroy` again
   ([how](../guides/proxmox-automation-account.md#left-over-vms-and-disks)).
5. If the token may not list the left-over disks of an id, the run is DESTROYED and the command and
   the event log say that they were not checked. "Nothing of it is left" is printed only when that
   was seen.
6. The run's secrets, its state and its inventory are deleted last. The record, the events and the
   logs stay.
7. `reset` is a destruction and a new deployment with the same scenario, revision, seed, mode,
   placement and variant. It is a new run, with its own id and passwords. A request that could not
   be deployed again is refused before anything is destroyed.

## Consequences

- (+) No mistake in a tag, an id or a name can delete a machine that is not the run's.
- (+) A destruction needs no host to answer and no admin path, and can be run again from any state.
- (−) After a killed engine or a power cut during provisioning, someone deletes the VMs by hand.
- (−) Until the token may read the disks of the lab's ids, each destruction ends with a warning.

## Update — 2026-12-28

Points 3 and 5 relied on a privilege on `/vms/<id>` to list the disks of a VM that is gone. The first run
destroyed with it showed that Proxmox deletes every permission on `/vms/<id>` together with the VM
(`remove_vm_access`), so the grant lasts for one run. It is no longer asked for.

The engine now reads the result of each VM's last destruction since the run began, which the token may do for
its own tasks. An older one says nothing: every run gives its VMs the same ids.
`OK` means that every disk was deleted. A disk that could not be removed ends it in `WARNINGS`, and then, or
if there is no such task, the command and the event log say which VMs to check by hand.
