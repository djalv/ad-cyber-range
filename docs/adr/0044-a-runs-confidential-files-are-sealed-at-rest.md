# ADR 0044 — A run's confidential files are sealed at rest, and its record outlives it

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

A run's directory held Terraform's state, the definition, the inventory and the passwords of every account in the
clear, readable by root only. Whoever got a copy of the controller's disk or of a backup of the container had all of
them. The specification asks for state that is encrypted at rest (§13.6) and for a record of every run: its images
and tools, how long each step took, what failed and how it ended (R07). The record knew only the states and the
finished phases, and a destruction erased the list of what the run had owned.

## Considered alternatives

- **Terraform's own state encryption.** Only OpenTofu has it, and it would leave the passwords, the inventory and the
  definition in the clear.
- **An encrypted file system for the runs.** The key would be loaded for as long as the controller is up, so a
  copied disk is useless but a copied directory is not, and the container would need rights on the host.
- **Encrypt each file on its own.** Their names say what a run is made of, and a crash could leave files of two
  different moments. One archive is replaced in one step.
- **Decrypt to a RAM disk while a phase runs.** A power cut in the middle of Terraform would then lose the only
  record of which VMs exist. What an interrupted operation wrote last has to survive on the disk.

## Decision

1. When an operation on a run ends, well or badly, everything in its directory but the record, the events, the
   verdicts of the gates and the masked logs goes into one archive, `confidential.age`, encrypted with the
   controller's key. The files are deleted after the archive has been decrypted and compared.
2. The next operation opens the archive under the installation lock, and deletes it once every file is in place. So
   there is always exactly one truth, and an interrupted operation is resumed from what it wrote last.
3. The list names what stays readable, not what is secret. A file that a new role leaves there is sealed without
   anybody having to remember it.
4. `deploy` seals and opens a test value before it creates anything. A run that could not be sealed never starts.
5. After gate G6 has passed, everything but the readable files is deleted. `adlab upgrade` does the same for the runs
   that older versions destroyed.
6. The record gets the template of each image, the versions of the code and the tools, every step with its start,
   end and failure, and all the resources the run ever owned. `adlab status` shows them, and `adlab runs` lists every
   run. The modes that hide the family see its phases as numbers, and never the images, the reasons or the seed.

## Consequences

- (+) A copy of a run's directory, or of the container's disk without the age identity, gives nothing away.
- (+) How long each phase takes, and which image or tool a failure came with, can be compared between runs.
- (−) While an operation is under way, or after it was killed, the files are readable by root, as before. `adlab
  doctor` warns about it, and the next operation on the run seals them.
- (−) The age identity is on the same controller. This protects copies, not a controller somebody is root on.
- (−) Without the identity a run cannot be destroyed by adlab either: its VMs have to be removed by hand. The
  identity is already the one thing to keep apart (docs/guides/backups.md).
- (−) Terraform cannot be run by hand in a run's directory without opening the archive first.
