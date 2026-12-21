# Role `scenario_ad01` — AD-01 Cerberus exercise variants

This role carries AD-01's **risk condition**: the lab's deliberate weakness, confined to the lab
and committed here (AGENTS.md, ADR-0025). Reusable roles stay secure by default; only a
`scenario_*` role applies a family's condition, and the per-run secret never enters the
repository.

## Family at a high level

- **Theme.** Service accounts: the boundary between a user identity and an identity that runs an
  application. The briefing asks the student to explain why *the mere existence of a service
  principal name (SPN) is not a finding*, and to assess the exposure that comes from **how a
  service identity's password is managed**.
- **Secure baseline (public, in this repo).** `service_accounts` creates a group managed service
  account (gMSA); `app_iis` runs the internal site's application pool under it, with an HTTP SPN;
  `target_artifact` publishes a fictitious contracts register with auditing (SACL) on. On its own,
  this baseline is **sound** — an SPN on a well-managed identity is normal.
- **The condition (`default`).** A classic user-type service account, `svc-helios-sync`, left
  over from a legacy export job and never migrated to the gMSA: a human-chosen password drawn per
  run from a small pattern space and never rotated (`password never expires`, `cannot change
  password`), RC4 still permitted, an SPN of its own and no privilege beyond `Domain Users`, so
  it reaches the contracts register the way the staff do. The gMSA `gmsa-webapp` stays untouched
  and is the **distractor**: the same observation, an SPN, on a well-managed identity is not a
  finding.
- **Hardened variant.** `hardened` changes nothing: the gMSA baseline already is the fix. The
  application keeps working and the exposure is absent. It is the default, so a checkout that
  selects no variant configures a **safe** lab.

## Variants

| Variant | File | What the student finds |
|---|---|---|
| `default` | [`tasks/default.yml`](tasks/default.yml) | The exposure the briefing describes: a service ticket that can be guessed offline, and the identity it belongs to |
| `hardened` (default) | [`tasks/hardened.yml`](tasks/hardened.yml) | Nothing: the application runs under its gMSA and no legacy account exists |

Select one with `-e adlab_variant=default` (or `hardened`); `scenario_ad01_variant` carries the
choice and a missing variant file is an error, never a silent skip.

## Per-run secret

The legacy account's password is **not in this repository and not in the public `seed`**: the
variant draws it once, on the first application, from a small pattern space and records it in
`adlab_run_dir/ad-01-secrets.yml` on the controller (owner-only, next to
`identity-passwords.yml`). Reruns read it back and never reset it. Every task that carries the
secret is `no_log`. Remove the file with the run's directory on destroy.

## Hiding the condition for a course

The condition above is public, so a self-study student who reads this role has the answer; the
briefing asks them not to. A course whose condition must stay hidden can still override the
variant from the controller's private manifest area (ADR-0025): when
`ADLAB_PRIVATE_DIR/AD-01/<variant>.yml` exists (default `/root/.config/adlab/private/AD-01/`,
mode 0600), the role applies that file instead of the committed one.

```bash
dir="${ADLAB_PRIVATE_DIR:-/root/.config/adlab/private}/AD-01"
mkdir -p "$dir"; chmod 700 "$dir"
cp ansible/roles/scenario_ad01/tasks/default.yml "$dir/default.yml"   # then edit it there
chmod 600 "$dir/default.yml"   # run with: -e adlab_variant=default
```

A private copy is never committed: it lives outside the repository, and its per-run secret stays
in the run's directory, never in the public `seed`.

## Gate

The G5 scenario gate (defined with the engine, plan days 36+) checks this family's invariants per
variant: in `default`, the exposure the briefing describes is present and confined to the lab; in
`hardened`, it is absent and the application still serves.
