# Ansible — configuration layer

Ansible converges systems: network/DNS, time sync, domain controller install, domain join,
applications, synthetic business data, and validation. Playbooks are composed **by phase** and
reflect service dependencies; reusable **roles** represent services and capabilities (AD DS,
DNS, members, files, apps, PKI, database, telemetry, users, test data).

- Idempotent tasks are distinguished from one-time instance-creation operations.
- The inventory is **derived from provisioning outputs** (not hand-maintained for secrets).
- Reference collections: [`microsoft.ad`], [`ansible.windows`] and `community.general`, pinned in
  `collections/requirements.yml`. The OPNsense gateway is not configured by Ansible (ADR-0023).

> After release, Ansible must not undo legitimate changes the student made during the exercise.

## Running against a run

After the run is applied (`terraform/README.md`), open the admin path on OPNsense
(`php /root/admin-path.php on`, [networking/wireguard](../networking/wireguard/README.md)): the
lab answers the controller only while it is on. Then, on the controller:

```bash
cd /root/ad-cyber-range
set -a; . ./.env; set +a; eval "$(adlab-secrets env)"
terraform/stacks/run/run.sh inventory lab-local-01-ad01-0001
ansible/run-playbook.sh lab-local-01-ad01-0001 playbooks/ping.yml
ansible/run-playbook.sh lab-local-01-ad01-0001 playbooks/common.yml
```

Close the path afterwards (`php /root/admin-path.php off`, which also kills the controller's
open states). The engine will do both through the OPNsense API (plan day 38).

`run.sh inventory` writes two files into the run's directory
(`~/.local/share/adlab/runs/<run_id>/`, owner-only):

- **`inventory.yml`**, from `terraform output -json`. Hosts are grouped by OS family (`windows`,
  `linux`), which carries the connection settings, and by role (`dc`, `app`, `workstation`, ...).
  It holds no secret: a Windows host's `ansible_password` is a reference to
  `adlab_bootstrap_passwords[inventory_hostname]`.
- **`credentials.yml`**: that map, one bootstrap password per VM from the state's sensitive
  output, each marked `!unsafe` so Ansible never templates it. `run-playbook.sh` passes it with
  `-e @credentials.yml`. Never run it with `-vvv`, which prints connection variables.

Windows hosts are reached over **WinRM on HTTPS (5986) with NTLM**, as the local Administrator,
through the WireGuard admin peer. Certificate validation is off on this path only: each VM's
listener has a self-signed certificate made by cloudbase-init, and the tunnel and ADMIN_PATH
contain the risk ([ADR-0002](../docs/adr/0002-ansible-for-configuration.md)).

## Playbooks and roles

| Playbook | Hosts | Does |
|---|---|---|
| `playbooks/ping.yml` | `windows` | `ansible.windows.win_ping` over WinRM |
| `playbooks/common.yml` | `windows` | the `common` role |
| `playbooks/site.yml` | phases | phase 1 `common.yml`; phase 2 AD DS (plan day 21) |

**`roles/common`**: the baseline every Windows host gets before its own role.

| Task | Setting |
|---|---|
| Time zone | `common_time_zone`, `UTC` |
| Time source | `NtpServer` = the segment's gateway (`.1`, OPNsense, stratum 2) with flag `0x8`, `Type` = `NTP`; W32Time automatic. Members move to the domain hierarchy after they join (day 21 onward) |
| Windows Update | automatic updates off (`NoAutoUpdate` policy): the lab has no Internet |
| Windows Firewall | on in every profile |

On day 20 it ran twice against AD-01 (`dc01`, `app01`, `ws01`). The first run made 4–5 changes
per host; the second made none (`changed=0`). Afterwards every host was in UTC, synchronized
from its own gateway at stratum 3, with automatic updates off and all three firewall profiles on.

## Linting

`ansible-lint` (production profile, strict) runs from the repository root, where
`ansible/ansible.cfg` is not read. CI first installs `collections/requirements.yml` and sets
`ANSIBLE_ROLES_PATH=ansible/roles`; `make lint` sets the same roles path.

[`microsoft.ad`]: https://docs.ansible.com/ansible/latest/collections/microsoft/ad/index.html
[`ansible.windows`]: https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html
