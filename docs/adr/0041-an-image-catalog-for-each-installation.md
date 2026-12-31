# ADR 0041 — An image catalog for each installation

- **Status:** Accepted
- **Date:** 2026-12-31
- **Deciders:** Platform maintainer

## Context

The three templates of the reference installation were built by hand from the Packer definitions, and what is
in them was written by hand in `packer/BUILDS.md`. Nothing told whether a template was still the one that
was built, and the end of Windows 11's evaluation was a sentence in a document. `adlab doctor` looked only
at the template's name.

Specification §10.2 asks for immutable templates with their origin recorded, and §3.1 forbids redistributing
media or keys. An installer for other people's machines cannot ship an image either: each operator has to
build it, from media they downloaded.

## Considered alternatives

- **A catalog in the repository.** It could only describe the maintainer's templates. Another installation has
  other builds, on other dates, that end on other days.
- **Tags or notes on the template itself.** They are on the thing they should vouch for: whoever changes the
  template can change them too.
- **A checksum of the disks.** It is the only proof of their content. Reading 100 GB of thin volumes before each
  run takes minutes, and needs root on the node, which the engine must not have.
- **A separate `adlab images build`.** Another plan, another approval and another lock, for something without
  which the host is not ready.

## Decision

1. **Two kinds of file.** `packer/images.yaml` says how an image is made: its media with their digests, the
   license terms, its VM IDs and how long its evaluation lasts. The **catalog** is what one installation built:
   one record per release, in `images/` next to the runs.
2. **The installation file asks for a revision.** A release's VM ID is its base's ID plus its revision, so
   declaring 9012 asks for `win11-ent-r002`. A revision that exists is never built again, so the old one stays
   until somebody removes it. An image has nine revisions.
3. **`adlab install` builds what is missing**, in the plan and under the approval of ADR-0034, after the
   accounts and the storage. An image never holds up the rest of the plan. What a build waits for (a medium to
   download, room on the storage, a run to be destroyed, credentials) is `by hand`, with what to do.
4. **The operator brings the media and accepts the terms.** The plan names the page and the file name of each
   medium. The node compares each one with its digest before the first build. A build does not start until the
   terms are accepted, at the prompt or with `--accept-licenses`, and the record says when.
5. **A release is checked twice for secrets.** Inside the image, right before sysprep, `check-secrets.ps1`
   removes the answer files, logs and history of the build, and stops it if a password, a private key or a saved
   credential stays. On the node, a template with a CD, a personal setting or a card outside `vmbr1` gets no
   record.
6. **The fingerprint** is a SHA-256 of all the template's settings. `adlab doctor` compares it, and so do
   `deploy`, `reset` and `next` before they create or destroy anything. A template that is missing, not
   recorded, altered or expired is refused, and so is the containment probe's. A warning starts 21 days before
   an evaluation ends.
7. **Templates that already exist are adopted**: checked and recorded, not built again. An interrupted
   installation goes on the same way.
8. **`adlab images remove` is the only way to destroy a release.** It lists the families that use the image, and
   refuses if the installation file declares the release or while there is a run. The record stays, so that a
   name never means two builds.
9. `packer/BUILDS.md` is generated from the reference installation's records, in `packer/builds/`.

## Consequences

- (+) One command goes from the media to a recorded template, and it says when each one expires.
- (+) A template changed by hand is noticed before a run is made from it.
- (−) **The fingerprint does not cover what is inside the disks.** It covers their names. Proxmox keeps a
  template's disks read-only, and only root on the node can write to them.
- (−) After this version is installed, runs are refused until `adlab install` has recorded the templates.
- (−) The first two Windows releases were built before the check inside the image existed. Their build password
  was replaced in every clone's first boot, which was tested then, but nobody looked for other leftovers.
- (−) Proxmox forgets an administrator's session after two idle hours, and one Packer build may take longer. The
  build is then kept but not recorded, and running `adlab install` again adopts it, without its commit and the
  time the terms were accepted. An administrator's API token (`--user`) has no such limit.
- (−) Whoever can write the controller's files can write the catalog. It protects from mistakes and drift, not
  from an administrator.
- (−) The Linux probe is still built by a script, as root on the node: Proxmox allows nobody else to import a
  cloud image. The plan gives the command, and the result is adopted.
- (−) A copy of a release on another node (ADR-0024) needs its own record. The catalog has room for it; the
  copy itself is a later task.
- The builds were tested against imitations of Proxmox and Packer. The first real one is the next Windows 11
  revision, due before 2027-02-26.
