# Ansible — configuration layer

Ansible converges systems: network/DNS, time sync, domain controller install, domain join,
applications, synthetic business data, and validation. Playbooks are composed **by phase** and
reflect service dependencies; reusable **roles** represent services and capabilities (AD DS,
DNS, members, files, apps, PKI, database, telemetry, users, test data).

- Idempotent tasks are distinguished from one-time instance-creation operations.
- The inventory is **derived from provisioning outputs** (not hand-maintained for secrets).
- Reference collections: [`microsoft.ad`], [`ansible.windows`], and the community OPNsense
  collection. Collection versions are pinned in `collections/requirements.yml`.

> After release, Ansible must not undo legitimate changes the student made during the exercise.
> Status: **reference stubs** (M0); real roles land in M1+.

[`microsoft.ad`]: https://docs.ansible.com/ansible/latest/collections/microsoft/ad/index.html
[`ansible.windows`]: https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html
