# Proxmox automation accounts

Terraform and Packer reach Proxmox through two **API tokens with the least privilege their job
needs**, never through `root@pam` (ADR-0012). Both live only on the controller (`adlab-ctl`, see
the [network plan](../network-plan.md)). Set up on plan day 7.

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

## ACLs

Granted to each user **and** to its token: with privilege separation a token's rights are the
intersection of both.

| Path | Terraform | Packer | Why |
|---|---|---|---|
| `/pool/adlab` | `AdlabTerraform` | `AdlabPacker` | Every lab VM and template lives in this pool |
| `/storage/local-lvm` | `PVEDatastoreUser` | `PVEDatastoreUser` | Disks of lab VMs and templates |
| `/storage/local` | — | `AdlabIsoUser` | Read the ISOs, upload the generated answer-file CD |
| `/sdn/zones/localnetwork/vmbr1` | `PVESDNUser` | `PVESDNUser` | Attach NICs to the lab bridge, and only to it |

**Deliberately not granted:** anything on `/` or `/nodes`, every `Sys.*` privilege (`Sys.Console`
is a root shell on the node, `Sys.Modify` changes its network), `Permissions.Modify`,
`User.Modify`, `Realm.*`, `Pool.Allocate`, `SDN.Allocate`, the `vmbr0` bridge, snapshots,
backups and migration. The provider's own example role grants most of these; it is a starting
point, not a recommendation. If a later day needs more (for example read-only `Sys.Audit` on
`/nodes/pve01` for the provider), add that one privilege and record why here.

## Tokens

- Privilege separation on (`privsep=1`), expiry **2027-06-30**. Rotate before then: create a new
  token, store it, re-run the tests below, delete the old one.
- A token's secret is shown once, at creation. It was piped from `pveum user token add` straight
  into the secret store, without passing through a terminal, a file or the shell history.

## The secret store

On the controller, `/root/.config/adlab/` (mode 700):

- `age-identity.txt`: the age identity. **Back it up apart from the store** (a password manager):
  without it the store cannot be read.
- `secrets.env.age`: `NAME=value` lines encrypted to that identity: `PROXMOX_VE_API_TOKEN`
  (Terraform, `user!token=secret`) and `PROXMOX_TOKEN` (Packer). This file is what the weekly
  backup copies ([backups](./backups.md)).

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
