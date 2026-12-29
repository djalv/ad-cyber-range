# ADR 0023 — Automating OPNsense: scripts on the gateway for the base, the API for each run

- **Status:** Accepted
- **Date:** 2026-11-28
- **Deciders:** Platform maintainer

## Context

[ADR-0007](./0007-opnsense-dedicated-firewall.md) chose a dedicated OPNsense automated through
the community Ansible collection, with the API validated per version. Building the gateway on
plan days 8–10 (OPNsense 26.1) showed two different kinds of change:

- **The permanent base**, set once and rarely touched: interface names, management on the WAN,
  the default-deny policy, the aliases, the WireGuard instance and its peers. It must exist
  before any credential for remote automation does. Parts of it, such as the interfaces and the
  WAN address, can only be set from the console.
- **Per-run changes**, which the engine makes many times: the content of `RUN_SCOPE`, opening and
  closing ADMIN_PATH, and later adding, replacing and revoking student peers.

In 26.1 the web UI's only firewall rules page is the new rule model (*Firewall › Rules [new]*),
whose fields have their own validation. The collection was never installed or tested against
it.

## Considered alternatives

- **The community Ansible collection for everything** (ADR-0007): one more dependency that has to
  follow OPNsense releases, untested on 26.1. The controller would need an API key with rights
  over the whole configuration from day 8 on.
- **The REST API from the controller for everything**: no extra dependency, but the same broad
  API key from the start, before the policy that protects the lab exists.
- **PHP scripts run on the gateway with OPNsense's own models** for the base, and **the REST API
  from the engine** for per-run changes (chosen).

## Decision

- The permanent base is applied by the scripts in `networking/opnsense/`: `bootstrap.php`,
  `wireguard.php`, `policy.php` and `admin-path.php`. They are versioned, idempotent, run as root
  on the gateway over SSH, and validate through the same models as the web UI. They own the
  objects whose descriptions start with `adlab: `, and the gateway's configuration history keeps
  every revision.
- Per-run changes go through the REST API from the engine (`networking/opnsense.py`, plan
  day 38). It uses an API user that may touch only the per-run objects, with validated TLS.
- Ansible configures the guests (ADR-0002), not the gateway.

## Consequences

- (+) No remote credential for the gateway exists until day 38, and then only with the
  privileges of a run. Validation is the web UI's own.
- (+) Every script can be run again to restore the intended state. Running `policy.php` again
  also closes ADMIN_PATH (fail closed, ADR-0012).
- (−) Two mechanisms touch the gateway. The boundary between them is explicit: the scripts own
  the base, and the engine owns only `RUN_SCOPE`, the ADMIN_PATH rules' enabled flag and the
  student peers.
- (−) The scripts use OPNsense internals (model classes, configd actions), so every OPNsense
  upgrade reruns them against the version recorded in the support matrix. ADR-0007's "API
  validated per version" becomes "scripts and API client validated per version".
- (−) Specification §13.4 ("Automating OPNsense with Ansible") is superseded by this ADR.
- Gates: after any rerun of the scripts or an OPNsense upgrade, G2 runs again
  ([ADR-0011](./0011-mandatory-isolation-validation.md)).

## Update — 2026-12-27 (plan day 38)

What the engine owns is now two tables in pf's memory and the student's key, not an alias and the
enabled flag of two rules ([ADR-0029](./0029-the-engine-opens-access-through-two-tables.md)).

## Update — 2026-12-27 (plan day 51)

A new gateway no longer starts from the installer's DVD, the console menu and `bootstrap.php`. It
starts from the official nano image and a generated `config.xml` that OPNsense's own importer reads
from a CD at the first boot ([how](../../networking/opnsense/README.md#a-new-gateway-from-the-image)).

- **The image is verified, not built.** A Packer build would type into the installer's menus, which
  change between versions, and would leave us an image to keep up to date.
- **Everything secret is made per installation**, by the program that writes the CD: the root
  password, the certificate and the SSH host keys. Nothing secret is in the image or the repository.
- **The generated configuration is closed.** It has the interfaces, the web UI and SSH on the WAN, and
  no rule for the lab. `policy.php`, `wireguard.php` and `api-access.php` still own the rest, so there
  is one source for the rules.
- **Terraform owns the VM, not its configuration**, in a separate state with `prevent_destroy`. Its
  provider uses an administrator's credentials, given for that one apply.
- (−) If the importer is missed, the image's own configuration comes up. The network cards are
  therefore unplugged until `first_boot.py` has seen the import succeed.
- (−) VM 201 stays as it was made on day 8 and is not in this state.

## Update — 2026-12-29 (plan day 52)

`adlab gateway` replaces `wireguard.php` and `policy.php`
([ADR-0036](./0036-the-gateways-policy-is-a-transaction.md)). The base still changes over SSH, as root and
through OPNsense's own models, but the policy lives in Python and one program carries it out.
