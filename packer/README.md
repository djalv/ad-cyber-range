# Packer — base images

Packer builds versioned, generalized, bootstrap-ready templates from **legally obtained** media:
Windows Server, Windows client, and Linux. Each image records edition, version, media origin,
checksum (when available), code revision, and installed tools.

- `windows-server/`, `windows-client/`, `linux/` — one template definition per edition.
- Each approved template gets an **immutable identifier**. Updating an image produces a **new
  revision**, never a silent in-place replacement.
- Images are functional and reasonably hardened; pedagogical differences belong to the scenario
  role, not to a collection of permanently fragile images.

> This project does **not** redistribute Windows ISOs or license keys. The operator supplies
> valid media/licenses. Provider/plugin versions are pinned before publishing an installer.
> Status: **reference stubs** (M0); real builds land in M1.
