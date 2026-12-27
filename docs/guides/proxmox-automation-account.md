# Proxmox automation accounts

Terraform and Packer reach Proxmox through two **API tokens with the least privilege their job
needs**, never through `root@pam` (ADR-0012). Both live only on the controller (`adlab-ctl`, see
the [network plan](../network-plan.md)). Set up on plan day 7.

`adlab install` makes everything on this page, or completes it
([how to run it](./command-line.md#prepare-the-host)). It keeps to the lists below, which are also in
`src/adlab/engine/installer.py`: change both together.

## Accounts and roles

| User | Token | Used by | Role on `/pool/adlab` |
|---|---|---|---|
| `adlab@pve` | `adlab@pve!terraform` | Terraform (`bpg/proxmox`) | `AdlabTerraform` |
| `packer@pve` | `packer@pve!packer` | Packer (`proxmox-iso`) | `AdlabPacker` |

Both users have **no password**: only their tokens can sign in.

| Role | Privileges |
|---|---|
| `AdlabTerraform` | `VM.Allocate`, `VM.Audit`, `VM.Clone`, `VM.Config.CDROM`, `VM.Config.CPU`, `VM.Config.Cloudinit`, `VM.Config.Disk`, `VM.Config.HWType`, `VM.Config.Memory`, `VM.Config.Network`, `VM.Config.Options`, `VM.PowerMgmt`, `VM.GuestAgent.Audit`, `Pool.Audit` |
| `AdlabPacker` | the same, plus `VM.Console` (Packer types the Windows boot command over VNC) |
| `AdlabIsoUser` | `Datastore.Audit`, `Datastore.AllocateTemplate` |
| `AdlabNodeAudit` | `Sys.Audit`, to read the node's memory (below) |
| `AdlabDiskAudit` | `VM.Config.Disk`, to see left-over disks (below) |

## ACLs

Granted to each user **and** to its token: with privilege separation a token's rights are the
intersection of both.

| Path | Terraform | Packer | Why |
|---|---|---|---|
| `/pool/adlab` | `AdlabTerraform` | `AdlabPacker` | Every lab VM and template lives in this pool |
| `/storage/local-lvm` | `PVEDatastoreUser` | `PVEDatastoreUser` | Disks of lab VMs and templates |
| `/storage/local` | — | `AdlabIsoUser` | Read the ISOs |
| `/storage/adlab-build` | — | `PVEDatastoreAdmin` | Upload the generated answer-file CD and delete it after the build (day 13) |
| `/sdn/zones/localnetwork/vmbr1` | `PVESDNUser` | `PVESDNUser` | Attach NICs to the lab bridge |
| `/nodes/pve01` | `AdlabNodeAudit` | — | [Read the node's memory](#reading-a-nodes-memory) |
| `/vms/1001` to `/vms/1005` | `AdlabDiskAudit` | — | [See left-over disks](#left-over-vms-and-disks) |
| `/sdn/zones/localnetwork/vmbr0` | — | `PVESDNUser` | Image builds run on the management network (day 13) |

**Deliberately not granted:** anything on `/`, every `Sys.*` privilege but `Sys.Audit` on the one node
(`Sys.Console` is a root shell on it, `Sys.Modify` changes its network), `Permissions.Modify`,
`User.Modify`, `Realm.*`, `Pool.Allocate`, `SDN.Allocate`, the `vmbr0` bridge to Terraform,
`Datastore.Allocate` on `local` (it would delete any ISO or backup there), snapshots, backups and
migration.

Day 13 added two grants for Packer:

- **The `vmbr0` bridge**, because image builds run on the management network.
- **The storage `adlab-build`** (a directory, `/var/lib/adlab-build`, for ISOs and snippets only). Packer
  uploads the answer-file CD there, and that CD holds the build password, so Packer must be able
  to delete it. Deleting a volume needs `Datastore.Allocate`, and `adlab-build` is the only
  storage where it has that right. A directory storage's path cannot be changed after creation,
  so the right cannot be pointed at the ISO library.

Tags cannot be set when a VM is created: Proxmox checks tag permissions on `/vms/<id>` alone, and
a new VM's rights come only from the pool. The provider's own example role grants most of these; it is a starting
point, not a recommendation. If a later day needs more (for example read-only `Sys.Audit` on
`/nodes/pve01` for the provider), add that one privilege and record why here.

Day 17 confirmed the set is enough for the `vm` module, with no new grant:

- **Tags work through Terraform.** `bpg/proxmox` clones first, into the pool, and sets the tags in
  the configuration update that follows, when the pool's rights already apply.
- **A clone needs `SDN.Use` on the template NIC's bridge.** Proxmox checks it before cloning,
  since the clone copies that NIC. The Terraform token has `vmbr1` only, so release templates keep
  their NIC there, link down ([`scripts/template-nic-to-lab.sh`](../../scripts/template-nic-to-lab.sh)).
  The token's first clone of a template still on `vmbr0` was refused with a 403 and created
  nothing. Granting `vmbr0` instead would let Terraform put lab VMs on the management network.

## Left-over VMs and disks

`adlab destroy` deletes only what is in the run's Terraform state, and reports the rest
([ADR-0027](../adr/0027-destroy-by-state-prove-by-tag.md)). For a VM it names, check the tag on the
Proxmox host, delete the VM, and run `adlab destroy` again:

```bash
qm config 1001 | grep ^tags       # must show run-<run id>
qm stop 1001 && qm destroy 1001 --purge --destroy-unreferenced-disks 1
```

**On `pve01`, not granted yet: seeing left-over disks.** It is in the plan of `adlab install`. The token's rights come from the pool, and a disk whose
VM is gone is in no pool, so Proxmox leaves it out of the list. `adlab destroy` then says "not
checked". To check by hand: `pvesm list local-lvm`, where no `vm-10xx-` volume should remain
between runs. To let the engine check, grant one privilege on the ids a run may use: from 1001, as
many as your largest family has VMs. It gives no right on any other VM, nor on a template:

```bash
pveum role add AdlabDiskAudit --privs VM.Config.Disk
for id in 1001 1002 1003 1004 1005; do
  pveum acl modify /vms/$id --users adlab@pve --tokens 'adlab@pve!terraform' --roles AdlabDiskAudit
done
```

Do not grant `Datastore.Allocate` on `local-lvm` instead: it also deletes the gateway's disk.

## Reading a node's memory

**On `pve01`, not granted yet:** it is in the plan of `adlab install`. Proxmox shows a node's free memory only to an account with `Sys.Audit` on it. Without
it `adlab doctor` says `UNKNOWN` and `adlab deploy` refuses every run: nobody can tell whether the host has
room for it ([ADR-0033](../adr/0033-a-run-is-admitted-against-what-is-free-now.md)).

`Sys.Audit` changes nothing, but it reads more than the memory: the node's status, services, packages,
disks and network, and the system report, which quotes the host's network and firewall files and the
configuration of **every** VM, personal ones included, without their passwords (read in Proxmox VE 9.3's own
`Nodes.pm` and `Report.pm`). Proxmox has no narrower privilege for the memory. It is worth granting because the token never
leaves the controller, whose administrator already manages the host, and because the alternative is to plan a
run without knowing what else uses the host. The role is given on this node only, never on `/`. To grant it:

```bash
pveum role add AdlabNodeAudit --privs Sys.Audit
pveum acl modify /nodes/pve01 --users adlab@pve --tokens 'adlab@pve!terraform' --roles AdlabNodeAudit
```

`adlab doctor` compares the token's rights with this page: what is missing fails, and what is beyond it is a
warning.

## A read-only token is enough to discover a host

`adlab init` describes a host with seven `GET` requests. The role `PVEAuditor`, which can change nothing,
covers them all. These are the permissions Proxmox VE 9.3 declares for each path in its own API:

| Path | What it asks for | Without it |
|---|---|---|
| `/version`, `/nodes` | any account | |
| `/nodes/NODE/status` | `Sys.Audit` on the node | the CPU and the memory are `UNKNOWN` |
| `/nodes/NODE/storage` | `Datastore.Audit` or `Datastore.AllocateSpace` on each storage | the storage is left out of the list |
| `/nodes/NODE/network` | `SDN.Audit` or `SDN.Use` on each bridge | the bridge is left out of the list |
| `/pools` | `Pool.Audit` on each pool | the pool is left out of the list |
| `/cluster/resources?type=vm` | `VM.Audit` on each VM | the VM is left out of the list |

Proxmox leaves out what a token may not see without saying so. `adlab init` therefore says "the token sees no
pool called adlab", not that there is none.

## Tokens

- Privilege separation on (`privsep=1`), expiry **2027-06-30** on `pve01`; `adlab install` gives 180 days.
  Once a token has expired, or its secret is not in the store, `adlab install` gives it a new secret. To
  rotate one earlier, create it again by hand, store it and re-run the tests below.
- A token's secret is shown once, at creation. It was piped from `pveum user token add` straight
  into the secret store, without passing through a terminal, a file or the shell history.

## The secret store

On the controller, `/root/.config/adlab/` (mode 700):

- `age-identity.txt`: the age identity. **Back it up apart from the store** (a password manager):
  without it the store cannot be read.
- `secrets.env.age`: `NAME=value` lines encrypted to that identity: `PROXMOX_VE_API_TOKEN`
  (Terraform, `user!token=secret`) and `PROXMOX_TOKEN` (Packer). This file is what the weekly
  backup copies ([backups](./backups.md)).

The command is [`scripts/adlab-secrets.sh`](../../scripts/adlab-secrets.sh), installed as
`/usr/local/bin/adlab-secrets`. The identity has to exist first:

```bash
install -m 700 scripts/adlab-secrets.sh /usr/local/bin/adlab-secrets
install -d -m 700 /root/.config/adlab
(umask 077 && age-keygen -o /root/.config/adlab/age-identity.txt)   # refuses to replace one
```

```bash
adlab-secrets list                          # names only
printf '%s\n' "$value" | adlab-secrets set NAME   # value from stdin, never the command line
eval "$(adlab-secrets env)"                 # export the secrets into this shell
```

Non-secret settings live in the repository clone's git-ignored `.env`: the endpoints
(`https://pve01.neto-lab.lan:8006/`), `PROXMOX_USERNAME=packer@pve!packer`, the node and the pool.
The controller trusts the Proxmox CA (`/usr/local/share/ca-certificates/pve01-root-ca.crt`), so
no client needs an "insecure" TLS option.

## Tests

Run on the controller after any change to roles, ACLs or tokens. Results on day 7:

| Token | Request | Result |
|---|---|---|
| terraform | `GET /pools/adlab` | 200 |
| terraform | `GET /cluster/resources?type=vm` | 200, **0** of the host's 4 guests visible |
| terraform | `GET` / `PUT /nodes/pve01/qemu/101/config` (a personal VM) | 403 / 403 |
| terraform | `GET /nodes/pve01/lxc/200/config` (the controller) | 403 |
| terraform | `POST /nodes/pve01/qemu` without the pool | 403 (no VM created) |
| terraform | `POST /nodes/pve01/termproxy` (node shell) | 403 |
| terraform | `GET /access/users` | 200, 0 users visible |
| terraform | `GET /nodes/pve01/storage/local-lvm/content` | 200 |
| terraform | `GET /nodes/pve01/storage/local/content` | 403 |
| packer | `GET /nodes/pve01/storage/local/content` | 200 (the ISOs) |
| packer | `GET /nodes/pve01/qemu/102/config` (a personal VM) | 403 |
| packer | `POST /nodes/pve01/termproxy` | 403 |

Pass the token as a header file so it never appears in the process list:

```bash
curl -H @<(printf 'Authorization: PVEAPIToken=%s\n' "$PROXMOX_VE_API_TOKEN") \
  https://pve01.neto-lab.lan:8006/api2/json/pools/adlab
```

## Revoking

`pveum user token remove adlab@pve terraform` (or `packer@pve packer`) cuts access at once; the
ACLs given to the token go with it. These accounts replace the pre-plan `terraform-prov@pve`,
which had roles on `/` and a token without privilege separation or expiry; it was revoked after
the day 4 review. Its custom roles `TerraformProv` and `TerraformRole` are unused and are left
for the maintainer to delete (`pveum role delete`).
