# Windows Server 2022 Standard Core

An unattended install of the evaluation media into a Proxmox template (plan day 13). Updates,
cloudbase-init, sysprep and the first released revision (`r001`) come on day 14. Until then the
template is **not generalized**: never clone it.

| File | What it does |
|---|---|
| `windows-server.pkr.hcl` | The `proxmox-iso` source and the provisioning |
| `variables.pkr.hcl` | Node, pool, VM ID (9000), media, the build bridge and the sensitive build password |
| `autounattend.pkrtpl.xml` | Rendered onto a generated CD: VirtIO drivers in WinPE, UEFI partitions, Standard Core, the Administrator password, one automatic logon |
| `setup-winrm.pkrtpl.ps1` | Runs at that first logon: VirtIO drivers and the QEMU guest agent, IPv6 off, WinRM over HTTPS from the controller only |

## The VM

| Item | Value |
|---|---|
| Firmware | OVMF (UEFI) with Microsoft's Secure Boot keys, machine `q35` |
| CPU / RAM | 2 cores `x86-64-v2-AES`, 4 GB |
| Disk | 40 GB on `local-lvm`, VirtIO SCSI (single), raw, discard, SSD, I/O thread |
| Network | VirtIO on `vmbr0`, address from the home router's DHCP; Packer reads it from the guest agent |
| Media | `sata0` the Windows ISO, `sata1` virtio-win 0.1.285, `sata2` the generated CD; all removed from the template |
| Image | `Windows Server 2022 SERVERSTANDARDCORE`, index 1 of the evaluation ISO (build 20348.587) |

## Run it

On the controller, from the repository clone (`xorriso` builds the CD):

```bash
cd /root/ad-cyber-range
set -a; . ./.env; set +a          # PROXMOX_URL, PROXMOX_USERNAME
eval "$(adlab-secrets env)"       # PROXMOX_TOKEN, WINDOWS_BUILD_PASSWORD
cd packer/windows-server
packer init .
PKR_VAR_build_password="$WINDOWS_BUILD_PASSWORD" packer validate .
PKR_VAR_build_password="$WINDOWS_BUILD_PASSWORD" packer build -timestamp-ui .
```

`WINDOWS_BUILD_PASSWORD` is generated on the controller straight into the secret store, never
displayed. It lives only during the build: day 14's sysprep and cloudbase-init replace it.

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
