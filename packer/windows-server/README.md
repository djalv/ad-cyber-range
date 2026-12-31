# Windows Server 2022 Standard Core

Two Packer builds, run on the controller (plan days 13 and 14):

| Build | From | Does | Template |
|---|---|---|---|
| `base` | the evaluation ISO | unattended install, Windows Update, component cleanup | 9000 `tpl-ws2022-core-base`: **not generalized**, cloned only by `release` |
| `release` | a full clone of 9000 | cloudbase-init, sysprep | `tpl-ws2022-core-rNNN` at 9000 + NNN (`r001` = 9001): what scenarios clone |

The slow part (updates) lives in `base`, rebuilt when updates matter. `release` takes minutes, so
cloudbase-init and sysprep can change without waiting for Windows Update. A release is immutable:
a new revision gets a new VM ID, and the reference installation's are in [`../BUILDS.md`](../BUILDS.md).

| File | What it does |
|---|---|
| `windows-server.pkr.hcl` | Both sources (`proxmox-iso`, `proxmox-clone`) and both builds |
| `variables.pkr.hcl` | Node, pool, VM IDs, media, the cloudbase-init release and its SHA-256, the build bridge, the sensitive build password |
| `autounattend.pkrtpl.xml` | Rendered onto a generated CD: the VirtIO disk driver in WinPE, UEFI partitions, Standard Core, WinRM over HTTP closed, the Administrator password, one automatic logon |
| `sysprep/Unattend.xml` | The answer file sysprep generalizes the release with |

Shared with [windows-client](../windows-client/README.md), in `../windows-common/` (since day 15):

| File | What it does |
|---|---|
| `setup-winrm.pkrtpl.ps1` | Runs at that first logon: closes WinRM over HTTP, installs the VirtIO drivers (the network starts here) and the QEMU guest agent, turns IPv6 off, starts WinRM and opens it over HTTPS to the controller only |
| `scripts/install-update.ps1` | Installs a cumulative update from Microsoft's catalog, when one is pinned |
| `scripts/install-cloudbase-init.ps1` | Downloads the pinned cloudbase-init MSI, checks its SHA-256 and Authenticode signature, installs it as LocalSystem |
| `cloudbase-init/` | Its configuration (service and specialize stage) and `specialize.ps1` |
| `scripts/check-secrets.ps1` | Runs right before sysprep: removes the build's answer files, logs and history, and stops the release if a password, a private key or a saved credential stays |
| `scripts/sysprep.ps1` | `sysprep /generalize /oobe /quit` with the answer file; fails unless the image is sealed |

## The VM

| Item | Value |
|---|---|
| Firmware | OVMF (UEFI) with Microsoft's Secure Boot keys, machine `q35` |
| CPU / RAM | 2 cores `x86-64-v2-AES`, 4 GB |
| Disk | 40 GB on `local-lvm`, VirtIO SCSI (single), raw, discard, SSD, I/O thread |
| Network | VirtIO on `vmbr0` during the builds, address from the home router's DHCP; Packer reads it from the guest agent |
| Media | `sata0` the Windows ISO, `sata1` virtio-win 0.1.285, `sata2` the generated CD; all removed from the template |
| Cloud-init | The release template carries an empty cloud-init drive (`ide`); Proxmox fills it as configdrive2 for Windows |
| Image | `Windows Server 2022 SERVERSTANDARDCORE`, index 1 of the evaluation ISO (build 20348.587, updated by `base`) |

## Run it

`adlab install` does all of this and records the release
([guide](../../docs/guides/command-line.md#build-the-images)). To work on the definition itself, run Packer by hand
on the controller, from the repository clone (`xorriso` builds the CD), and use a VM ID that no installation
file declares:

```bash
cd /root/ad-cyber-range
set -a; . ./.env; set +a          # PROXMOX_URL, PROXMOX_USERNAME
eval "$(adlab-secrets env)"       # PROXMOX_TOKEN, WINDOWS_BUILD_PASSWORD
cd packer/windows-server
packer init .
export PKR_VAR_build_password="$WINDOWS_BUILD_PASSWORD"
packer validate .
packer build -only='base.*' -force -timestamp-ui .     # when updates matter (30 min or more)
packer build -only='release.*' -timestamp-ui .         # bump image_revision and vm_id first
```

Then, as root on `pve01`, move the release's NIC to the lab bridge with the link down:
`scripts/template-nic-to-lab.sh <vm_id>`. A clone copies the template's NIC, and the Terraform token
may not use `vmbr0`, so it cannot clone a template left there (plan day 17). The base stays on
`vmbr0`: only Packer clones it.

`WINDOWS_BUILD_PASSWORD` is generated on the controller straight into the secret store, never
displayed, and used only by the builds.

## What a clone gets

Proxmox attaches a configdrive2 drive: the address and the password in `meta_data.json` and
`openstack/content/0000`, the host name only in the cloud-config `user_data`. Cloudbase-init reads it
in two stages:

- **sysprep's specialize pass** (`Unattend.xml`), before the first logon:
  1. `specialize.ps1` removes the build's WinRM firewall rule and certificate, and replaces the
     Administrator password with a random one nobody keeps. If that cannot be confirmed, the account
     is disabled.
  2. cloudbase-init (`cloudbase-init-unattend.conf`) sets the Administrator password from
     `cipassword` (`SetUserPasswordPlugin`) and the host name from the user data (`UserDataPlugin`,
     the VM's name cut to 15 characters).
- **the service, at the first boot** (`cloudbase-init.conf`): the static address from `ipconfig0`,
  the extended system volume, and an HTTPS WinRM listener (5986, self-signed certificate, Basic
  over TLS). WinRM over HTTP stays closed by the firewall.

The password is set in the specialize stage, not by the service, because the service can start
while specialize is still running. In the first test it set the password before `specialize.ps1`
ran, which then overwrote it.

## Security notes

- **Fail closed on the password.** The build password exists in the base and in the release
  template, but never survives into a clone. A clone deployed without `cipassword`, or whose
  cloudbase-init fails, keeps an unknown random password.
- **The configuration drive holds the password in clear text** (`openstack/latest/meta_data.json`,
  `admin_pass`), and any local user can read a CD. On a pentest lab that is an unintended path to
  administrator. Proxmox also writes it into `user_data` (`password:`), and keeps `cipassword` in
  clear text in the VM's configuration, which only administrators of the host can read. After the
  first boot, the deployment must:
  - delete the drive and `cipassword` (`qm set <id> --delete ide0,cipassword`);
  - power-cycle the VM, because the drive cannot be removed or ejected live and the deletion stays
    pending until then;
  - rotate the password.

  The day 14 test clone did the first two by hand; the engine owns all three from plan day 34.
- **The template's disk holds the build password's hash.** Reading it needs Proxmox
  administration, which is already root on the host. Rotate `WINDOWS_BUILD_PASSWORD` before a
  build if that ever changes.

## Activation

The lab has no Internet, so clones never activate. A WS2022 evaluation clone starts in its grace
period: `LicenseStatus` 2 (OOB grace) with 14,400 minutes, 10 days, checked on day 15. That outlasts
a run, since every run starts from fresh clones. Windows 11 behaves differently
([windows-client](../windows-client/README.md#activation)).

## Traps met on day 13

- **Tags break the VM creation** with `403 … (/vms/9000, VM.Config.Options)`: Proxmox checks tag
  permissions on the VM path alone, and a VM being created is not in the pool yet. The template
  sets no tags.
- **Deleting the generated CD needs `Datastore.Allocate`.** Without it the CD, which contains the
  build password, stays on the storage. It now goes to the storage `adlab-build`, where the Packer
  token holds that right and nothing else lives.
- **"Press any key to boot from CD or DVD"** lasts a few seconds: the boot command presses Enter
  six times from two seconds after power-on. The boot order puts the disk first, so later reboots
  skip the DVD.
- **WinRM over HTTP was briefly open to the whole home LAN.** Windows Server lets WinRM in from the
  local subnet by default. Setup carries any driver loaded in WinPE into the installed system, so
  with NetKVM among the WinPE drivers the network came up during the specialize pass, before
  anything could close the port. A probe from `pve01` found 5985 open: until the first-logon script
  ran in the first build, and for about 15 seconds after closing it in specialize. Now WinPE loads
  only the disk driver. The network starts when the first-logon script installs the VirtIO
  drivers, after it has closed WinRM over HTTP. The specialize pass closes it too, as a second
  layer.

The fourth day 13 build was watched from `pve01`, a host on the build network that is not the
controller. Each round probed 5985 and 5986, from the VM's first DHCP lease until it became a
template: no WinRM port ever answered.

## Traps met on day 14

- **Windows Update stopped at 2023-11.** It installed KB5032198 (build 20348.2113), the .NET and
  Defender updates, then reported nothing more, while Microsoft's catalog lists monthly cumulative
  updates up to 2026-11. `base` therefore installs the month's cumulative update from the catalog
  first (`install-update.ps1`): pinned by KB, URL and SHA-256, checked for Microsoft's signature,
  cumulative, and carrying its own servicing stack. Windows Update then adds what it offers on top
  (.NET, Defender).
- **Installing an `.msu` over WinRM**: `wusa.exe` refuses to run in a WinRM session, BITS fails
  there, and this DISM rejects an `.msu` with exit code 50 ("The request is not supported"). The
  script downloads with `Invoke-WebRequest`, expands the package and adds its cabinets with DISM,
  the servicing stack (`SSU-*.cab`) first. DISM's 3010 means "restart needed", so the provisioner
  accepts it, and a `windows-restart` follows.
- **The clone builder fills in its own defaults** (512 MB, one core, an LSI controller the image
  has no driver for) for anything the source does not set, so `release` repeats the hardware in
  full.
- **Sysprep cannot take an `/unattend` path with spaces**, even quoted ("Malformed command line"
  in `setuperr.log`), and without `/quiet` it waits on an error dialog nobody sees in a WinRM
  session. `sysprep.ps1` copies the answer file to `System32\Sysprep\unattend.xml` and passes
  `/quiet`.
- **A release cannot be tried while `base` rebuilds:** `-force` deletes template 9000 when the
  base build starts.
- **A `RunSynchronous` command longer than 259 characters invalidates the whole answer file.**
  Setup stops on "Windows could not parse or process unattend answer file … for pass
  [specialize]", and no command runs. The cleanup and the lock therefore live in `specialize.ps1`.
- **Proxmox's configdrive2 has no host name in `meta_data.json`**, so `SetHostNamePlugin` finds
  none ("Hostname not found in metadata"). The cloud-config `hostname:` in the user data is read by
  `UserDataPlugin`, which skips the other keys Proxmox writes there (`users: [default]`,
  `password:`).
- **`CreateUserPlugin` fails on the existing Administrator** ("Cannot load user profile: The device
  is not ready") and is not used.
