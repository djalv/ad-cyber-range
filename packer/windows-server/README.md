# Windows Server 2022 Standard Core

An unattended install of the evaluation media into a Proxmox template (plan day 13). Updates,
cloudbase-init, sysprep and the first released revision (`r001`) come on day 14. Until then the
template is **not generalized**: never clone it.

| File | What it does |
|---|---|
| `windows-server.pkr.hcl` | The `proxmox-iso` source and the provisioning |
| `variables.pkr.hcl` | Node, pool, VM ID (9000), media, the build bridge and the sensitive build password |
| `autounattend.pkrtpl.xml` | Rendered onto a generated CD: the VirtIO disk driver in WinPE, UEFI partitions, Standard Core, WinRM over HTTP closed, the Administrator password, one automatic logon |
| `setup-winrm.pkrtpl.ps1` | Runs at that first logon: closes WinRM over HTTP, installs the VirtIO drivers (the network starts here) and the QEMU guest agent, turns IPv6 off, opens WinRM over HTTPS to the controller only |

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
- **WinRM over HTTP was briefly open to the whole home LAN.** Windows Server lets WinRM in from the
  local subnet by default. Setup carries any driver loaded in WinPE into the installed system, so
  with NetKVM among the WinPE drivers the network came up during the specialize pass, before
  anything could close the port. A probe from `pve01` found 5985 open: until the first-logon script
  ran in the first build, and for about 15 seconds after closing it in specialize. Now WinPE loads
  only the disk driver. The network starts when the first-logon script installs the VirtIO
  drivers, after it has closed WinRM over HTTP. The specialize pass closes it too, as a second
  layer.

## Verified on day 13

The fourth build (3 min 51 s), watched from `pve01`, a host on the build network that is not the
controller. Each round probed 5985 and 5986, from the VM's first DHCP lease until it became a
template: no WinRM port ever answered. Packer still connected from the controller. The build log
records the result of the provisioning:

- Windows Server 2022 Standard Evaluation 10.0.20348, time zone UTC;
- `QEMU-GA` and `WinRM` running;
- IPv6 unbound from the adapter;
- both "Windows Remote Management (HTTP-In)" rules disabled;
- the HTTPS rule limited to 192.168.1.240.

The generated CD was deleted from `adlab-build` and nothing was left on `local`.
