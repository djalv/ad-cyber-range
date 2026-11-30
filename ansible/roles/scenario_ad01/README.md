# Role `scenario_ad01` — AD-01 Cerberus exercise variant

This role is the **seam** between the public lab infrastructure and the private exercise. It ships
**no risk condition**: AGENTS.md and the specification (§5, §8.1) keep every family's deliberate
weakness, its per-run secret and its answer key **outside this repository**. The committed role
only loads the variant the operator has placed in their private manifest.

## Family at a high level

- **Theme.** Service accounts: the boundary between a user identity and an identity that runs an
  application. The briefing asks the student to explain why *the mere existence of a service
  principal name (SPN) is not a finding*, and to assess the exposure that comes from **how a
  service identity's password is managed**.
- **Secure baseline (public, in this repo).** `service_accounts` creates a group managed service
  account (gMSA); `app_iis` runs the internal site's application pool under it, with an HTTP SPN;
  `target_artifact` publishes a fictitious contracts register with auditing (SACL) on. On its own,
  this baseline is **sound** — an SPN on a well-managed identity is normal.
- **The condition (private).** The `default` variant, supplied from the private manifest, is what
  turns the baseline into the exercise. It is intentionally **not** in this repository.
- **Hardened variant.** The `hardened` variant leaves the gMSA baseline in place: the application
  keeps working and the exposure is gone. It is the default here, so a checkout with no private
  manifest configures a **safe** lab.

## How the seam works

- `scenario_ad01_variant` chooses `default` or `hardened` (from `adlab_variant`; default `hardened`).
- `scenario_ad01_private_tasks` points at `ADLAB_PRIVATE_DIR/AD-01/<variant>.yml`, outside the
  repo (default `/root/.config/adlab/private/AD-01/`). If the file exists, it is included; if not,
  the role is a no-op and the secure baseline stands.
- The operator's private task file is where the variant's behavior lives. Keep it out of Git
  (`ADLAB_PRIVATE_DIR` is not under the repository), and keep its per-run secret in the secret
  store, never in the public `seed`.

## Gate

The G5 scenario gate (defined with the engine, plan days 36+) checks this family's invariants per
variant: in `default`, the exposure the briefing describes is present and confined to the lab; in
`hardened`, it is absent and the application still serves. G5 runs from the private manifest, like
this role, so its checks are not published here.
