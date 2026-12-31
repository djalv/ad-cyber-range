# Packer — base images

Packer builds versioned, generalized, bootstrap-ready templates from **legally obtained** media:
Windows Server, Windows client, and Linux. Each image records edition, version, media origin,
checksum (when available), code revision, and installed tools.

- `windows-server/`, `windows-client/`, `linux/` — one template definition per edition.
- Each approved template gets an **immutable identifier**. Updating an image produces a **new
  revision**, never a silent in-place replacement.
- [`images.yaml`](./images.yaml) says how each image is made: media and digests, license terms, VM IDs, how
  long its evaluation lasts. `adlab install` builds what the installation file declares and the host lacks, and
  records it ([guide](../docs/guides/command-line.md#build-the-images),
  [ADR-0041](../docs/adr/0041-an-image-catalog-for-each-installation.md)).
- Images are functional and reasonably hardened; pedagogical differences belong to the scenario
  role, not to a collection of permanently fragile images.

> This project does **not** redistribute Windows ISOs or license keys. The operator supplies
> valid media/licenses. Provider/plugin versions are pinned before publishing an installer.
> Status: `windows-server/` builds Windows Server 2022 Core (days 13–14) and `windows-client/`
> Windows 11 Enterprise (day 15), sharing `windows-common/`. The Linux probe (day 16) comes from
> Debian's cloud image through `scripts/build-probe-template.sh`, not Packer: importing a cloud image
> is reserved to root on the host. `linux/` is still a reference stub. The reference
> installation's releases are in [BUILDS.md](./BUILDS.md), generated from [`builds/`](./builds/) by `make builds`.

## Where builds run

On the controller (`adlab-ctl`), with the `packer@pve!packer` token, never from a workstation.
Build VMs sit on `vmbr0`, the management network: a controlled infrastructure phase, with WinRM
accepted from the controller only. They never touch the lab bridge (`vmbr1`), and the build
variables refuse it. CDs that Packer generates (they carry the build password) go to the storage
`adlab-build`, where the token may delete them after the build
([automation accounts](../docs/guides/proxmox-automation-account.md)).
